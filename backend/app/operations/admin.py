from app.models.api import AuditView, JobView, ProviderStatus
from app.operations.catalog import provider_statuses
from app.ports.grants import GrantRepository


class AdminOperations:
    def __init__(self, repository: GrantRepository) -> None:
        self.repository = repository

    def providers(self) -> list[ProviderStatus]:
        return [ProviderStatus(**item) for item in provider_statuses()]

    def jobs(self, workspace_id: str) -> list[JobView]:
        return self.repository.list_jobs(workspace_id)

    def audits(self, workspace_id: str) -> list[AuditView]:
        return self.repository.list_audits(workspace_id)
