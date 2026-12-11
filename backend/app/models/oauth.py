from dataclasses import dataclass

from pydantic import BaseModel

from app.models.api import WorkspaceView


class OAuthStart(BaseModel):
    url: str


@dataclass(frozen=True)
class OAuthContext:
    workspace: WorkspaceView
    intent: str
    owner_id: str | None
    invitation_hash: str | None
    verifier: str
    nonce: str


@dataclass(frozen=True)
class OAuthRegistration:
    client_id: str
    client_secret: str
    authorize_url: str
    token_url: str
    jwks_url: str
    issuer: str
    scope: str
    redirect_uri: str


@dataclass(frozen=True)
class CredentialSnapshot:
    id: str
    workspace_id: str
    owner_id: str | None
    purpose: str
    version: int
    value: dict
