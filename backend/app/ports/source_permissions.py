from typing import Protocol

from app.models.rag import Decision, SourceRef


class SourcePermissionRepository(Protocol):
    def verdict(self, user_id: str, ref: SourceRef) -> Decision: ...
    def update_own(self, user_id: str, document_id: str, decision: str) -> None: ...
