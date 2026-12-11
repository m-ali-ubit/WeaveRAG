from hashlib import sha256

from app.models.records import PreparedDocument
from app.ports.ingestion import IngestionRepository

"""Deterministic development text processing."""


def chunk_text(text: str, size: int = 120, overlap: int = 20) -> list[str]:
    if size <= 0 or overlap < 0 or overlap >= size:
        raise ValueError("Invalid chunk parameters")
    if len(text.encode()) > 25 * 1024 * 1024:
        raise ValueError("Content too large")
    words = text.split()
    chunks = []
    start = 0
    while start < len(words):
        chunks.append(" ".join(words[start : start + size]))
        if start + size >= len(words):
            break
        start += size - overlap
    return chunks


def prepare_document(
    external_id: str, title: str, text: str, readers: frozenset[str] = frozenset()
) -> PreparedDocument:
    return PreparedDocument(
        external_id,
        title,
        sha256(text.encode()).hexdigest(),
        tuple(chunk_text(text)),
        readers,
    )


class IngestionOperations:
    def __init__(
        self, repository: IngestionRepository, documents: tuple[PreparedDocument, ...]
    ) -> None:
        self.repository = repository
        self.documents = documents

    def reconcile_job(self, job_id: str) -> None:
        context = self.repository.load_context(job_id)
        if not context or context.state in {"completed", "cancelled"}:
            return
        if not context.eligible:
            self.repository.reject_job(job_id, "cancelled", "GRANT_OR_SCOPE_CHANGED")
        elif context.connector != "demo":
            self.repository.reject_job(job_id, "failed", "CONNECTOR_NOT_IMPLEMENTED")
        else:
            self.repository.apply_job(job_id, self.documents)

    def seed(self) -> None:
        self.repository.seed(self.documents)
