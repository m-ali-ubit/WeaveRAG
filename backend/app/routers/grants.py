from fastapi import APIRouter

from app.models.api import GrantView, JobView, OperationView, SelectionInput, SyncView
from app.routers.dependencies import ContainerDep, CurrentUser

router = APIRouter(prefix="/api/v1/source-grants", tags=["sources"])


@router.get("", response_model=list[GrantView])
def grants(user: CurrentUser, container: ContainerDep) -> list[GrantView]:
    return container.grants.list_owned(user.id)


@router.post("/{connector}/authorize", response_model=OperationView)
def authorize(
    connector: str, user: CurrentUser, container: ContainerDep
) -> OperationView:
    container.grants.authorize(user.id, connector)
    return OperationView(status="linked")


@router.post("/{grant_id}/disconnect", response_model=OperationView)
def disconnect(
    grant_id: str, user: CurrentUser, container: ContainerDep
) -> OperationView:
    container.grants.disconnect(user.id, grant_id)
    return OperationView(status="disconnected")


@router.put("/{grant_id}/selection", response_model=OperationView)
def selection(
    grant_id: str, body: SelectionInput, user: CurrentUser, container: ContainerDep
) -> OperationView:
    container.grants.selection(user.id, grant_id, body.selected)
    return OperationView(status="updated")


@router.post("/{grant_id}/sync", response_model=SyncView, status_code=202)
def sync(grant_id: str, user: CurrentUser, container: ContainerDep) -> SyncView:
    return container.grants.sync(user.id, grant_id)


@router.get("/{grant_id}/sync-status", response_model=list[JobView])
def sync_status(
    grant_id: str, user: CurrentUser, container: ContainerDep
) -> list[JobView]:
    return container.grants.sync_status(user.id, grant_id)
