"""Whole repository calls run in workers; sessions never cross threads or awaits."""

from asyncer import asyncify

from app.models.api import CitationView, ConversationView
from app.models.rag import Answer, Evidence
from app.models.records import (
    AuthorizationSnapshot,
    Candidate,
    ChunkSnapshot,
    DemoDocumentSnapshot,
    MessageSnapshot,
    RequestSnapshot,
)
from app.ports.conversations import ConversationRepository
from app.ports.sync_rag import SyncRagRepository


class AsyncRagRepository:
    def __init__(self, repository: SyncRagRepository) -> None:
        self.repository = repository

    async def authorization_snapshot(
        self, user_id: str, candidate: Candidate
    ) -> AuthorizationSnapshot | None:
        return await asyncify(self.repository.authorization_snapshot)(
            user_id, candidate
        )

    async def candidate_identifiers(
        self, user_id: str, source_ids: tuple[str, ...], limit: int
    ) -> list[Candidate]:
        return await asyncify(self.repository.candidate_identifiers)(
            user_id, source_ids, limit
        )

    async def chunk_snapshots(self, candidate: Candidate) -> list[ChunkSnapshot]:
        return await asyncify(self.repository.chunk_snapshots)(candidate)

    async def claim_pending_request(self, request_id: str) -> RequestSnapshot | None:
        return await asyncify(self.repository.claim_pending_request)(request_id)

    async def request_snapshot(self, request_id: str) -> RequestSnapshot | None:
        return await asyncify(self.repository.request_snapshot)(request_id)

    async def persist_answer_with_lineage(
        self, request_id: str, answer: Answer, evidence: list[Evidence]
    ) -> bool:
        return await asyncify(self.repository.persist_answer_with_lineage)(
            request_id, answer, evidence
        )

    async def fail_running_request(self, request_id: str, code: str) -> None:
        await asyncify(self.repository.fail_running_request)(request_id, code)

    async def message_snapshot(
        self, user_id: str, message_id: str
    ) -> MessageSnapshot | None:
        return await asyncify(self.repository.message_snapshot)(user_id, message_id)

    async def citation_records(self, message: MessageSnapshot) -> list[CitationView]:
        return await asyncify(self.repository.citation_records)(message)

    async def citation_message_id(self, citation_id: str) -> str | None:
        return await asyncify(self.repository.citation_message_id)(citation_id)

    async def demo_documents(self, user_id: str) -> list[DemoDocumentSnapshot]:
        return await asyncify(self.repository.demo_documents)(user_id)

    async def record_feedback(self, user_id: str, message_id: str, rating: str) -> None:
        await asyncify(self.repository.record_feedback)(user_id, message_id, rating)


class AsyncHistoryRepository:
    def __init__(self, repository: ConversationRepository) -> None:
        self.repository = repository

    async def history(
        self, owner_id: str, conversation_id: str
    ) -> tuple[ConversationView, list[RequestSnapshot]]:
        return await asyncify(self.repository.history)(owner_id, conversation_id)
