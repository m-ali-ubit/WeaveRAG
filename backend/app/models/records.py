from dataclasses import dataclass

from app.models.rag import Answer, SourceRef


@dataclass(frozen=True)
class Candidate:
    document_id: str
    revision_id: str
    grant_id: str
    grant_generation: int


@dataclass(frozen=True)
class AuthorizationSnapshot:
    ref: SourceRef
    valid: bool


@dataclass(frozen=True)
class ChunkSnapshot:
    id: str
    text: str
    title: str
    locator: str
    source_url: str


@dataclass(frozen=True)
class RequestSnapshot:
    id: str
    owner_id: str
    conversation_id: str
    question: str
    source_ids: tuple[str, ...]
    state: str
    safe_error: str | None
    message_id: str | None = None


@dataclass(frozen=True)
class DependencySnapshot:
    id: str
    candidate: Candidate
    evidence_id: str
    chunk_id: str


@dataclass(frozen=True)
class MessageSnapshot:
    id: str
    answer: Answer
    dependencies: tuple[DependencySnapshot, ...]


@dataclass(frozen=True)
class DemoDocumentSnapshot:
    id: str
    title: str
    decision: str
    candidate: Candidate | None


@dataclass(frozen=True)
class OutboxEvent:
    id: str
    job_id: str


@dataclass(frozen=True)
class PreparedDocument:
    external_id: str
    title: str
    content_hash: str
    chunks: tuple[str, ...]
    readers: frozenset[str]


@dataclass(frozen=True)
class SyncContext:
    state: str
    grant_active: bool
    grant_selected: bool
    grant_generation: int
    job_generation: int
    connection_active: bool
    connector: str | None

    @property
    def eligible(self) -> bool:
        return (
            self.grant_active
            and self.grant_selected
            and self.connection_active
            and self.grant_generation == self.job_generation
        )
