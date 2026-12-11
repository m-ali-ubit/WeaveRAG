from typing import Protocol

from app.models.api import WorkspaceView
from app.models.identity import Principal
from app.models.oauth import CredentialSnapshot, OAuthContext, OAuthRegistration
from app.models.workspaces import VerifiedIdentity


class OAuthRepository(Protocol):
    def workspace(self, workspace_id: str) -> WorkspaceView: ...
    def begin(self, state: str, browser: str, context: OAuthContext) -> None: ...
    def consume(self, state: str, browser: str, now: float) -> OAuthContext: ...
    def complete(
        self, context: OAuthContext, identity: VerifiedIdentity, token: dict
    ) -> Principal: ...


class OAuthClient(Protocol):
    def exchange(
        self,
        registration: OAuthRegistration,
        code: str,
        verifier: str,
        nonce: str,
        workspace: WorkspaceView,
    ) -> tuple[VerifiedIdentity, dict]: ...
    def refresh(self, registration: OAuthRegistration, token: dict) -> dict: ...


class CredentialRepository(Protocol):
    def load(self, credential_id: str, workspace_id: str) -> CredentialSnapshot: ...
    def replace(self, snapshot: CredentialSnapshot, value: dict) -> bool: ...
