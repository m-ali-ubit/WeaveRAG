from typing import Protocol

from app.models.connections import (
    ConnectionInput,
    ConnectionView,
    SourceDocument,
    SwitchInput,
)
from app.models.identity import Principal
from app.models.workspaces import InvitationView


class ConnectionRepository(Protocol):
    def view(self, principal: Principal) -> ConnectionView: ...
    def configure(self, actor: Principal, input: ConnectionInput) -> None: ...
    def disconnect(self, actor: Principal) -> None: ...
    def switch(
        self, actor: Principal, input: SwitchInput, token_hash: str, expires_at: float
    ) -> InvitationView: ...
    def is_demo(self, user_id: str, connection_id: str) -> bool: ...
    def context(
        self,
        user_id: str,
        connection_id: str | None = None,
        admin: bool = False,
        require_roots: bool = True,
    ) -> dict: ...
    def apply(self, context: dict, documents: list[SourceDocument]) -> int: ...


class DocumentSource(Protocol):
    def validate_roots(self, token: str, roots: list[str]) -> None: ...
    def read(
        self, token: str, external_id: str, roots: list[str]
    ) -> SourceDocument: ...
    def discover(
        self, token: str, roots: list[str]
    ) -> tuple[list[SourceDocument], int]: ...
