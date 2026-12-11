from app.models.api import GrantView, JobView, SyncView
from app.models.errors import ApplicationError
from app.ports.grants import GrantRepository
from app.ports.ingestion import IngestionWorkflow


class GrantOperations:
    def __init__(
        self, repository: GrantRepository, ingestion: IngestionWorkflow
    ) -> None:
        self.repository = repository
        self.ingestion = ingestion

    def list_owned(self, owner_id: str) -> list[GrantView]:
        return self.repository.list_owned(owner_id)

    def authorize(self, owner_id: str, connector: str) -> None:
        if connector != "demo":
            raise ApplicationError(
                409,
                "Source linking is gated pending delegated authorization implementation",
            )
        self.repository.reconnect(owner_id)

    def disconnect(self, owner_id: str, grant_id: str) -> None:
        self.repository.disconnect(owner_id, grant_id)

    def selection(self, owner_id: str, grant_id: str, selected: bool) -> None:
        grant = self.repository.owned(owner_id, grant_id)
        if not grant.active:
            raise ApplicationError(409, "Reconnect the source first")
        self.repository.select_source(owner_id, grant_id, selected)

    def sync(self, owner_id: str, grant_id: str) -> SyncView:
        grant = self.repository.owned(owner_id, grant_id)
        if not grant.active or not grant.selected:
            raise ApplicationError(409, "Select an active source first")
        return self.repository.enqueue_sync_with_outbox(owner_id, grant_id)

    def sync_status(self, owner_id: str, grant_id: str) -> list[JobView]:
        return self.repository.sync_status(owner_id, grant_id)

    def run_demo_job(self, owner_id: str, job_id: str) -> None:
        self.repository.own_job(owner_id, job_id)
        self.ingestion.reconcile_job(job_id)
        self.repository.finish_demo_dispatch(job_id)
