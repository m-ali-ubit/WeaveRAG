from typing import Protocol

from app.models.rag import AccessVerdict, Answer, Evidence, SourceRef


class GenerationProvider(Protocol):
    async def generate(self, question: str, evidence: list[Evidence]) -> Answer: ...


class SourceConnector(Protocol):
    async def check_read_access(
        self, user_id: str, ref: SourceRef
    ) -> AccessVerdict: ...
