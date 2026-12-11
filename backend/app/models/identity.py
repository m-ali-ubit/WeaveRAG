from dataclasses import dataclass

from app.models.api import SessionView


@dataclass(frozen=True)
class Principal:
    id: str
    subject: str
    name: str
    role: str
    active: bool
    workspace_id: str = "demo"
    workspace_name: str = "Demo workspace"
    source: str = "demo"
    organization: str = ""
    generation: int = 1


@dataclass(frozen=True)
class SessionIdentity:
    principal: Principal
    csrf: str
    expires_at: float


@dataclass(frozen=True)
class LoginResult:
    token: str
    view: SessionView
