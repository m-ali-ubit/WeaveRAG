import threading
import time

from app.config import Settings
from app.models.api import WorkspaceView
from app.models.errors import ApplicationError
from app.operations.oauth import registration
from app.ports.oauth import CredentialRepository, OAuthClient


class TokenOperations:
    def __init__(
        self, repository: CredentialRepository, client: OAuthClient, settings: Settings
    ) -> None:
        self.repository, self.client, self.settings = repository, client, settings
        self._locks: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()

    def token(self, context: dict) -> str:
        credential_id = context["credential_id"]
        with self._guard:
            lock = self._locks.setdefault(credential_id, threading.Lock())
        with lock:
            snapshot = self.repository.load(credential_id, context["workspace_id"])
            if snapshot.value.get("expires_at", 0) <= time.time() + 60:
                workspace = WorkspaceView(
                    id=context["workspace_id"],
                    name="",
                    source=context["source"],
                    organization=context["organization"],
                    generation=context["generation"],
                )
                value = self.client.refresh(
                    registration(self.settings, workspace), snapshot.value
                )
                if not self.repository.replace(snapshot, value):
                    # Another process won the CAS or the credential was revoked. Never use losing tokens.
                    snapshot = self.repository.load(
                        credential_id, context["workspace_id"]
                    )
                    if snapshot.value.get("expires_at", 0) <= time.time() + 30:
                        raise ApplicationError(
                            401, "Source token changed; reconnect your account"
                        )
                    value = snapshot.value
            else:
                value = snapshot.value
            if not value.get("access_token"):
                raise ApplicationError(401, "Source identity is unavailable")
            return value["access_token"]
