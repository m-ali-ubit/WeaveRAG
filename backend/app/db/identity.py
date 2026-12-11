import time

from sqlalchemy import delete, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import Audit, SessionToken, User, Workspace
from app.models.errors import ApplicationError
from app.models.identity import Principal, SessionIdentity


def principal(user: User, workspace: Workspace) -> Principal:
    return Principal(
        user.id,
        user.subject,
        user.name,
        user.role,
        user.active,
        workspace.id,
        workspace.name,
        workspace.source,
        workspace.organization,
        workspace.generation,
    )


class SqlIdentityRepository:
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self.sessions = sessions

    def load_session_identity(self, hashed: str) -> SessionIdentity | None:
        with self.sessions() as db:
            session = db.get(SessionToken, hashed)
            user = db.get(User, session.user_id) if session else None
            workspace = db.get(Workspace, user.workspace_id) if user else None
            if not workspace or session.generation != workspace.generation:
                return None
            return SessionIdentity(
                principal(user, workspace), session.csrf, session.expires_at
            )

    def find_active_subject(self, subject: str) -> Principal | None:
        with self.sessions() as db:
            user = db.scalar(
                select(User).where(User.subject == subject, User.active.is_(True))
            )
            return (
                principal(user, db.get(Workspace, user.workspace_id)) if user else None
            )

    def create_session(
        self, hashed: str, user_id: str, csrf: str, expires_at: float
    ) -> None:
        with self.sessions.begin() as db:
            user = db.get(User, user_id)
            workspace = db.get(Workspace, user.workspace_id)
            db.add(
                SessionToken(
                    token_hash=hashed,
                    user_id=user_id,
                    csrf=csrf,
                    expires_at=expires_at,
                    generation=workspace.generation,
                )
            )
            db.add(
                Audit(
                    actor_id=user_id,
                    action="dev.login",
                    object_id=user_id,
                    result="ok",
                    created_at=time.time(),
                )
            )

    def delete_session(self, hashed: str) -> None:
        with self.sessions.begin() as db:
            db.execute(delete(SessionToken).where(SessionToken.token_hash == hashed))

    def check_ready(self) -> None:
        try:
            with self.sessions() as db:
                db.execute(text("SELECT 1"))
                db.execute(select(User.id).limit(1))
        except SQLAlchemyError:
            raise ApplicationError(503, "Database unavailable") from None
