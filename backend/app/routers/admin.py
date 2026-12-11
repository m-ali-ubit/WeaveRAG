from fastapi import APIRouter

from app.models.api import AuditView, JobView, ProviderStatus
from app.routers.dependencies import Administrator, ContainerDep

router = APIRouter(prefix="/api/v1/admin", tags=["administration"])


@router.get("/providers", response_model=list[ProviderStatus])
def providers(user: Administrator, container: ContainerDep) -> list[ProviderStatus]:
    return container.admin.providers()


@router.get("/jobs", response_model=list[JobView])
def jobs(user: Administrator, container: ContainerDep) -> list[JobView]:
    return container.admin.jobs(user.workspace_id)


@router.get("/audit", response_model=list[AuditView])
def audits(user: Administrator, container: ContainerDep) -> list[AuditView]:
    return container.admin.audits(user.workspace_id)
