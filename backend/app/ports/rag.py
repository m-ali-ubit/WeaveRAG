from typing import Protocol

from app.models.api import CitationView
from app.models.rag import Answer, Evidence
from app.models.records import (
    AuthorizationSnapshot,
    Candidate,
    ChunkSnapshot,
    DemoDocumentSnapshot,
    MessageSnapshot,
    RequestSnapshot,
)


class RagRepository(Protocol):
    """Local eligibility is evaluated identically on every fresh snapshot read."""

    async def authorization_snapshot(
        self, user_id: str, candidate: Candidate
    ) -> AuthorizationSnapshot | None: ...
    async def candidate_identifiers(
        self, user_id: str, source_ids: tuple[str, ...], limit: int
    ) -> list[Candidate]: ...
    async def chunk_snapshots(self, candidate: Candidate) -> list[ChunkSnapshot]: ...
    async def claim_pending_request(
        self, request_id: str
    ) -> RequestSnapshot | None: ...
    async def request_snapshot(self, request_id: str) -> RequestSnapshot | None: ...
    async def persist_answer_with_lineage(
        self, request_id: str, answer: Answer, evidence: list[Evidence]
    ) -> bool: ...
    async def fail_running_request(self, request_id: str, code: str) -> None: ...
    async def message_snapshot(
        self, user_id: str, message_id: str
    ) -> MessageSnapshot | None: ...
    async def citation_records(
        self, message: MessageSnapshot
    ) -> list[CitationView]: ...
    async def citation_message_id(self, citation_id: str) -> str | None: ...
    async def demo_documents(self, user_id: str) -> list[DemoDocumentSnapshot]: ...
    async def record_feedback(
        self, user_id: str, message_id: str, rating: str
    ) -> None: ...
