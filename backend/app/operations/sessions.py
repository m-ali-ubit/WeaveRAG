import hashlib
import secrets
import time
from collections.abc import Callable

from app.models.api import SessionView, UserView, WorkspaceView
from app.models.errors import ApplicationError
from app.models.identity import LoginResult, Principal
from app.ports.identity import IdentityRepository


def token_hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


class SessionOperations:
    def __init__(
        self,
        repository: IdentityRepository,
        session_hours: int,
        clock: Callable[[], float] = time.time,
        token_factory: Callable[[], str] = lambda: secrets.token_urlsafe(32),
    ) -> None:
        self.repository = repository
        self.session_hours = session_hours
        self.clock = clock
        self.token_factory = token_factory

    def login(self, subject: str) -> LoginResult:
        user = self.repository.find_active_subject(subject)
        if not user:
            raise ApplicationError(401, "User unavailable")
        token, csrf = self.token_factory(), self.token_factory()
        self.repository.create_session(
            token_hash(token), user.id, csrf, self.clock() + self.session_hours * 3600
        )
        return LoginResult(token, self._view(user, csrf))

    def authenticate(self, token: str, csrf: str, mutation: bool) -> Principal:
        session = self.repository.load_session_identity(token_hash(token))
        if (
            not session
            or session.expires_at <= self.clock()
            or not session.principal.active
        ):
            raise ApplicationError(401, "Authentication required")
        if mutation and not secrets.compare_digest(csrf, session.csrf):
            raise ApplicationError(403, "Request verification failed")
        return session.principal

    def require_admin(self, principal: Principal) -> Principal:
        if principal.role != "admin":
            raise ApplicationError(403, "Administrator access required")
        return principal

    def session(self, token: str) -> SessionView:
        principal = self.authenticate(token, "", False)
        session = self.repository.load_session_identity(token_hash(token))
        if not session or session.expires_at <= self.clock():
            raise ApplicationError(401, "Authentication required")
        return self._view(principal, session.csrf)

    def logout(self, token: str) -> None:
        self.repository.delete_session(token_hash(token))

    def check_ready(self) -> None:
        self.repository.check_ready()

    @staticmethod
    def _view(principal: Principal, csrf: str) -> SessionView:
        return SessionView(
            user=UserView(id=principal.id, name=principal.name, role=principal.role),
            workspace=WorkspaceView(
                id=principal.workspace_id,
                name=principal.workspace_name,
                source=principal.source,
                organization=principal.organization,
                generation=principal.generation,
            ),
            csrf_token=csrf,
            mode="development_mock" if principal.source == "demo" else "client",
        )
