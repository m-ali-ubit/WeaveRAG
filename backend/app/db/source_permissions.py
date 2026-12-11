from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db.audit import audit
from app.db.models import Document, MockPermission
from app.models.errors import ResourceUnavailable
from app.models.rag import Decision, SourceRef


class SqlSourcePermissions:
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self.sessions = sessions

    def verdict(self, user_id: str, ref: SourceRef) -> Decision:
        with self.sessions() as db:
            doc = db.scalar(
                select(Document).where(
                    Document.connection_id == ref.connection_id,
                    Document.namespace == ref.namespace,
                    Document.external_id == ref.external_id,
                )
            )
            if not doc:
                return Decision.DENY
            permission = db.scalar(
                select(MockPermission).where(
                    MockPermission.user_id == user_id,
                    MockPermission.document_id == doc.id,
                )
            )
            return Decision(permission.decision) if permission else Decision.DENY

    def update_own(self, user_id: str, document_id: str, decision: str) -> None:
        with self.sessions.begin() as db:
            permission = db.scalar(
                select(MockPermission).where(
                    MockPermission.user_id == user_id,
                    MockPermission.document_id == document_id,
                )
            )
            if not permission:
                raise ResourceUnavailable
            permission.decision = decision
            audit(db, user_id, "dev.access." + decision, document_id)
