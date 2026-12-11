import time

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import (
    Chunk,
    Connection,
    Document,
    Edge,
    Grant,
    MockPermission,
    Revision,
    SyncJob,
    User,
    Workspace,
)
from app.models.records import PreparedDocument, SyncContext


def activate_prepared(
    db: Session, connection: Connection, document: PreparedDocument
) -> Document:
    external_id, title = document.external_id, document.title
    doc = db.scalar(
        select(Document).where(
            Document.connection_id == connection.id,
            Document.namespace == connection.namespace,
            Document.external_id == external_id,
        )
    )
    if not doc:
        doc = Document(
            connection_id=connection.id,
            namespace=connection.namespace,
            external_id=external_id,
            title=title,
            source_url="",
            scope_generation=connection.scope_generation,
        )
        db.add(doc)
        db.flush()
    checksum = document.content_hash
    revision = db.scalar(
        select(Revision).where(
            Revision.document_id == doc.id, Revision.content_hash == checksum
        )
    )
    if not revision:
        revision = Revision(document_id=doc.id, content_hash=checksum)
        db.add(revision)
        db.flush()
        for ordinal, chunk in enumerate(document.chunks):
            db.add(
                Chunk(
                    revision_id=revision.id,
                    ordinal=ordinal,
                    text=chunk,
                    locator=f"Section {ordinal + 1}",
                )
            )
        db.flush()
    if doc.active_revision and doc.active_revision != revision.id:
        db.get(Revision, doc.active_revision).state = "superseded"
    revision.state = "active"
    doc.active_revision = revision.id
    return doc


def seed_demo(
    sessions: sessionmaker[Session], documents: tuple[PreparedDocument, ...]
) -> None:
    with sessions.begin() as db:
        if db.scalar(select(User.id).limit(1)):
            return
        workspace = db.get(Workspace, "demo")
        if not workspace:
            workspace = Workspace(id="demo", name="Demo workspace", source="demo")
            db.add(workspace)
            db.flush()
        users = {}
        for subject, name, role in [
            ("alice", "Alice Morgan", "user"),
            ("bob", "Bob Chen", "user"),
            ("admin", "Demo administrator", "admin"),
        ]:
            user = User(subject=subject, name=name, role=role)
            db.add(user)
            db.flush()
            users[subject] = user
        connection = Connection(
            connector="demo", name="Demo workspace", namespace="synthetic-v1"
        )
        db.add(connection)
        db.flush()
        workspace.active_connection_id = connection.id
        grants = {}
        for subject, user in users.items():
            grant = Grant(user_id=user.id, connection_id=connection.id)
            db.add(grant)
            db.flush()
            grants[subject] = grant
        for document in documents:
            doc = activate_prepared(db, connection, document)
            for subject in document.readers:
                db.add(Edge(grant_id=grants[subject].id, document_id=doc.id))
                db.add(MockPermission(user_id=users[subject].id, document_id=doc.id))


def run_sync(
    sessions: sessionmaker[Session],
    job_id: str,
    documents: tuple[PreparedDocument, ...],
) -> None:
    """Atomic idempotent demo sync. Real downloads/parsing are not enabled here."""
    with sessions.begin() as db:
        job = db.get(SyncJob, job_id)
        if not job or job.state in {"completed", "cancelled"}:
            return
        grant = db.get(Grant, job.grant_id)
        connection = db.get(Connection, grant.connection_id) if grant else None
        if (
            not grant
            or not grant.active
            or grant.generation != job.grant_generation
            or not grant.selected
            or not connection
            or not connection.active
        ):
            job.state = "cancelled"
            job.safe_error = "GRANT_OR_SCOPE_CHANGED"
            return
        if connection.connector != "demo":
            job.state = "failed"
            job.safe_error = "CONNECTOR_NOT_IMPLEMENTED"
            return
        # Reconciliation never restores revoked mock permissions.
        for document in documents:
            doc = activate_prepared(db, connection, document)
            permission = db.scalar(
                select(MockPermission).where(
                    MockPermission.user_id == grant.user_id,
                    MockPermission.document_id == doc.id,
                )
            )
            edge = db.scalar(
                select(Edge).where(
                    Edge.grant_id == grant.id, Edge.document_id == doc.id
                )
            )
            if permission and permission.decision == "allow" and not edge:
                db.add(Edge(grant_id=grant.id, document_id=doc.id))
        job.state = "completed"


def new_sync(db: Session, grant: Grant) -> SyncJob:
    pending = db.scalar(
        select(SyncJob).where(
            SyncJob.grant_id == grant.id,
            SyncJob.state == "pending",
            SyncJob.grant_generation == grant.generation,
        )
    )
    if pending:
        return pending
    job = SyncJob(
        grant_id=grant.id, grant_generation=grant.generation, created_at=time.time()
    )
    db.add(job)
    db.flush()
    return job


def sync_context(db: Session, job: SyncJob) -> SyncContext:
    grant = db.get(Grant, job.grant_id)
    connection = db.get(Connection, grant.connection_id) if grant else None
    return SyncContext(
        job.state,
        bool(grant and grant.active),
        bool(grant and grant.selected),
        grant.generation if grant else -1,
        job.grant_generation,
        bool(connection and connection.active),
        connection.connector if connection else None,
    )


class SqlIngestionRepository:
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self.sessions = sessions

    def load_context(self, job_id: str) -> SyncContext | None:
        with self.sessions() as db:
            job = db.get(SyncJob, job_id)
            return sync_context(db, job) if job else None

    def reject_job(self, job_id: str, state: str, code: str) -> None:
        with self.sessions.begin() as db:
            job = db.get(SyncJob, job_id)
            if job and job.state not in {"completed", "cancelled"}:
                job.state, job.safe_error = state, code

    def apply_job(self, job_id: str, documents: tuple[PreparedDocument, ...]) -> None:
        # run_sync rechecks grant/connection state in the same transaction as writes.
        run_sync(self.sessions, job_id, documents)

    def seed(self, documents: tuple[PreparedDocument, ...]) -> None:
        seed_demo(self.sessions, documents)
