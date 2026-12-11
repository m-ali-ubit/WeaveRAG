from asyncer import asyncify

from app.models.rag import AccessVerdict, Decision, SourceRef
from app.ports.source_permissions import SourcePermissionRepository


class MockSourceConnector:
    def __init__(self, repository: SourcePermissionRepository) -> None:
        self.repository = repository

    async def check_read_access(self, user_id: str, ref: SourceRef) -> AccessVerdict:
        verdict = await asyncify(self.repository.verdict)(user_id, ref)
        return AccessVerdict(decision=verdict, reason="synthetic_source_authority")


class DisabledSourceConnector:
    async def check_read_access(self, user_id: str, ref: SourceRef) -> AccessVerdict:
        return AccessVerdict(
            decision=Decision.UNKNOWN,
            reason="connector_not_verified",
            proof_method="none",
        )
