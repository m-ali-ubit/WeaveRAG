from app.models.errors import AccessUnavailable
from app.models.rag import Decision, Evidence
from app.models.records import Candidate
from app.ports.providers import SourceConnector
from app.ports.rag import RagRepository


class AuthorizationOperations:
    def __init__(self, repository: RagRepository, connector: SourceConnector) -> None:
        self.repository = repository
        self.connector = connector

    async def authorized(
        self, user_id: str, candidate: Candidate, diagnostics: list[str] | None = None
    ) -> bool:
        snapshot = await self.repository.authorization_snapshot(user_id, candidate)
        if not snapshot or not snapshot.valid:
            return False
        try:
            verdict = await self.connector.check_read_access(user_id, snapshot.ref)
        except Exception:
            # An untrusted connector failure cannot authorize a document.
            if diagnostics is not None:
                diagnostics.append("source_access_unavailable")
            return False
        if verdict.decision != Decision.ALLOW:
            if verdict.decision == Decision.UNKNOWN and diagnostics is not None:
                diagnostics.append("source_access_unavailable")
            return False
        fresh = await self.repository.authorization_snapshot(user_id, candidate)
        return bool(fresh and fresh.valid and fresh.ref == snapshot.ref)

    async def gate(self, user_id: str, evidence: list[Evidence]) -> None:
        checked = set()
        for item in evidence:
            candidate = Candidate(
                item.document_id, item.revision_id, item.grant_id, item.grant_generation
            )
            if candidate not in checked and not await self.authorized(
                user_id, candidate
            ):
                raise AccessUnavailable
            checked.add(candidate)
