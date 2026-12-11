import secrets

from fastapi import APIRouter, Response

from app.models.api import OperationView
from app.models.connections import (
    ConnectionInput,
    ConnectionView,
    SwitchInput,
    SyncResult,
)
from app.models.oauth import OAuthStart
from app.models.workspaces import InvitationLink
from app.routers.dependencies import Administrator, ContainerDep, CurrentUser

router = APIRouter(prefix="/api/v1/workspace/source", tags=["source configuration"])


@router.get("", response_model=ConnectionView)
def source(user: CurrentUser, container: ContainerDep) -> ConnectionView:
    return container.connections.view(user)


@router.put("", response_model=ConnectionView)
def configure(
    body: ConnectionInput, user: Administrator, container: ContainerDep
) -> ConnectionView:
    return container.connections.configure(user, body)


@router.post("/authorize", response_model=OAuthStart)
def authorize(
    response: Response, user: Administrator, container: ContainerDep
) -> OAuthStart:
    browser = secrets.token_urlsafe(32)
    result = container.oauth.start(user.workspace_id, "admin", None, browser, user)
    response.set_cookie(
        "weaverag_oauth",
        browser,
        httponly=True,
        samesite="lax",
        max_age=600,
        secure=container.settings.public_origin.startswith("https://"),
        path="/api/v1/oauth",
    )
    return result


@router.post("/disconnect", response_model=OperationView)
def disconnect(user: Administrator, container: ContainerDep) -> OperationView:
    container.connections.disconnect(user)
    return OperationView(status="disconnected")


@router.post("/switch", response_model=InvitationLink)
def switch(
    body: SwitchInput, user: Administrator, container: ContainerDep
) -> InvitationLink:
    return container.connections.switch(user, body)


@router.post("/sync", response_model=SyncResult)
def sync(user: Administrator, container: ContainerDep) -> SyncResult:
    return container.connections.sync(user)
