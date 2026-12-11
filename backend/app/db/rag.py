import time

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from app.db.audit import audit
from app.db.models import (
    ChatRequest,
    Chunk,
    Connection,
    Dependency,
    Document,
    Edge,
    Grant,
    Message,
    MockPermission,
    Revision,
    User,
    Workspace,
)
from app.models.api import CitationView
from app.models.rag import Answer, Evidence, SourceRef
from app.models.records import (
    AuthorizationSnapshot,
    Candidate,
    ChunkSnapshot,
    DemoDocumentSnapshot,
    DependencySnapshot,
    MessageSnapshot,
    RequestSnapshot,
)


def request_snapshot(db: Session, chat: ChatRequest) -> RequestSnapshot:
    message_id = db.scalar(select(Message.id).where(Message.request_id == chat.id))
    return RequestSnapshot(
        chat.id,
        chat.owner_id,
        chat.conversation_id,
        chat.question,
        tuple(chat.source_ids),
        chat.state,
        chat.safe_error,
        message_id,
    )


def eligible_document(
    db: Session, user_id: str, candidate: Candidate
) -> Document | None:
    # One SQL predicate is used before AND after external permission checks.
    return db.scalar(
        select(Document)
        .join(Connection, Connection.id == Document.connection_id)
        .join(Revision, Revision.id == Document.active_revision)
        .join(Grant, Grant.connection_id == Connection.id)
        .join(User, User.id == Grant.user_id)
        .join(Workspace, Workspace.id == User.workspace_id)
        .where(
            User.id == user_id,
            User.active.is_(True),
            Connection.workspace_id == User.workspace_id,
            Workspace.active_connection_id == Connection.id,
            Grant.id == candidate.grant_id,
            Grant.user_id == user_id,
            Grant.active.is_(True),
            Grant.selected.is_(True),
            Grant.generation == candidate.grant_generation,
            Document.id == candidate.document_id,
            Document.tombstoned.is_(False),
            Document.egress_approved.is_(True),
            Connection.active.is_(True),
            Connection.egress_approved.is_(True),
            Document.scope_generation == Connection.scope_generation,
            Document.active_revision == candidate.revision_id,
            Revision.state == "active",
            Revision.document_id == Document.id,
        )
    )


class SqlRagRepository:
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self.sessions = sessions

    def authorization_snapshot(
        self, user_id: str, candidate: Candidate
    ) -> AuthorizationSnapshot | None:
        with self.sessions() as db:
            doc = eligible_document(db, user_id, candidate)
            return (
                AuthorizationSnapshot(
                    SourceRef(
                        connection_id=doc.connection_id,
                        namespace=doc.namespace,
                        external_id=doc.external_id,
                    ),
                    True,
                )
                if doc
                else None
            )

    def candidate_identifiers(
        self, user_id: str, source_ids: tuple[str, ...], limit: int
    ) -> list[Candidate]:
        with self.sessions() as db:
            query = (
                select(
                    Document.id, Document.active_revision, Grant.id, Grant.generation
                )
                .join(Edge, Edge.document_id == Document.id)
                .join(Grant, Edge.grant_id == Grant.id)
                .join(Connection, Document.connection_id == Connection.id)
                .join(Revision, Revision.id == Document.active_revision)
                .join(User, User.id == Grant.user_id)
                .join(Workspace, Workspace.id == User.workspace_id)
                .where(
                    Grant.user_id == user_id,
                    User.active.is_(True),
                    Connection.workspace_id == User.workspace_id,
                    Workspace.active_connection_id == Connection.id,
                    Grant.connection_id == Document.connection_id,
                    Grant.active.is_(True),
                    Grant.selected.is_(True),
                    Connection.active.is_(True),
                    Connection.egress_approved.is_(True),
                    Document.tombstoned.is_(False),
                    Document.egress_approved.is_(True),
                    Document.scope_generation == Connection.scope_generation,
                    Revision.state == "active",
                    Revision.document_id == Document.id,
                )
            )
            if source_ids:
                query = query.where(Connection.id.in_(source_ids))
            return [
                Candidate(*row)
                for row in db.execute(query.order_by(Document.id).limit(limit))
            ]

    def chunk_snapshots(self, candidate: Candidate) -> list[ChunkSnapshot]:
        with self.sessions() as db:
            doc = db.get(Document, candidate.document_id)
            if not doc:
                return []
            return [
                ChunkSnapshot(
                    chunk.id, chunk.text, doc.title, chunk.locator, doc.source_url
                )
                for chunk in db.scalars(
                    select(Chunk).where(Chunk.revision_id == candidate.revision_id)
                )
            ]

    def claim_pending_request(self, request_id: str) -> RequestSnapshot | None:
        with self.sessions.begin() as db:
            claimed = db.execute(
                update(ChatRequest)
                .where(ChatRequest.id == request_id, ChatRequest.state == "pending")
                .values(state="running")
            )
            return (
                request_snapshot(db, db.get(ChatRequest, request_id))
                if claimed.rowcount
                else None
            )

    def request_snapshot(self, request_id: str) -> RequestSnapshot | None:
        with self.sessions() as db:
            chat = db.get(ChatRequest, request_id)
            return request_snapshot(db, chat) if chat else None

    def persist_answer_with_lineage(
        self, request_id: str, answer: Answer, evidence: list[Evidence]
    ) -> bool:
        with self.sessions.begin() as db:
            # Conditional UPDATE takes the row lock before writing message/lineage.
            # Cancellation cannot slip between an ORM read and this state transition.
            completed = db.execute(
                update(ChatRequest)
                .where(ChatRequest.id == request_id, ChatRequest.state == "running")
                .values(state="completed")
            )
            if not completed.rowcount:
                return False
            chat = db.get(ChatRequest, request_id)
            message = Message(
                conversation_id=chat.conversation_id,
                request_id=request_id,
                body=answer.model_dump(),
                created_at=time.time(),
            )
            db.add(message)
            db.flush()
            for item in evidence:
                db.add(
                    Dependency(
                        message_id=message.id,
                        document_id=item.document_id,
                        revision_id=item.revision_id,
                        chunk_id=item.chunk_id,
                        grant_id=item.grant_id,
                        grant_generation=item.grant_generation,
                        evidence_id=item.evidence_id,
                    )
                )
            return True

    def fail_running_request(self, request_id: str, code: str) -> None:
        with self.sessions.begin() as db:
            db.execute(
                update(ChatRequest)
                .where(ChatRequest.id == request_id, ChatRequest.state == "running")
                .values(state="failed", safe_error=code)
            )

    def recover_running_requests(self) -> None:
        with self.sessions.begin() as db:
            db.execute(
                update(ChatRequest)
                .where(ChatRequest.state == "running")
                .values(state="failed", safe_error="INTERRUPTED_REQUEST")
            )

    def message_snapshot(self, user_id: str, message_id: str) -> MessageSnapshot | None:
        with self.sessions() as db:
            message = db.get(Message, message_id)
            chat = db.get(ChatRequest, message.request_id) if message else None
            if not chat or chat.owner_id != user_id:
                return None
            dependencies = tuple(
                DependencySnapshot(
                    dep.id,
                    Candidate(
                        dep.document_id,
                        dep.revision_id,
                        dep.grant_id,
                        dep.grant_generation,
                    ),
                    dep.evidence_id,
                    dep.chunk_id,
                )
                for dep in db.scalars(
                    select(Dependency).where(Dependency.message_id == message_id)
                )
            )
            return MessageSnapshot(
                message.id, Answer.model_validate(message.body), dependencies
            )

    def citation_records(self, message: MessageSnapshot) -> list[CitationView]:
        displayed = {item.evidence_id for item in message.answer.citations}
        with self.sessions() as db:
            citations = []
            for dep in message.dependencies:
                if dep.evidence_id in displayed:
                    doc, chunk = db.get(Document, dep.candidate.document_id), db.get(
                        Chunk, dep.chunk_id
                    )
                    if doc and chunk:
                        citations.append(
                            CitationView(
                                id=dep.id,
                                evidence_id=dep.evidence_id,
                                title=doc.title,
                                locator=chunk.locator,
                                source_url=doc.source_url,
                                excerpt=chunk.text,
                            )
                        )
            return citations

    def citation_message_id(self, citation_id: str) -> str | None:
        with self.sessions() as db:
            dep = db.get(Dependency, citation_id)
            return dep.message_id if dep else None

    def demo_documents(self, user_id: str) -> list[DemoDocumentSnapshot]:
        with self.sessions() as db:
            rows = db.execute(
                select(MockPermission, Document)
                .join(Document)
                .where(MockPermission.user_id == user_id)
            )
            output = []
            for permission, doc in rows:
                grant = db.scalar(
                    select(Grant).where(
                        Grant.user_id == user_id,
                        Grant.connection_id == doc.connection_id,
                    )
                )
                candidate = (
                    Candidate(doc.id, doc.active_revision, grant.id, grant.generation)
                    if grant
                    else None
                )
                output.append(
                    DemoDocumentSnapshot(
                        doc.id, doc.title, permission.decision, candidate
                    )
                )
            return output

    def record_feedback(self, user_id: str, message_id: str, rating: str) -> None:
        with self.sessions.begin() as db:
            audit(db, user_id, "feedback." + rating, message_id)
