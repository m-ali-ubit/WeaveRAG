from fastapi import APIRouter

from app.models.api import OperationView, WorkspaceView
from app.models.workspaces import (
    InvitationLink,
    InvitationView,
    InviteInput,
    MemberView,
)
from app.routers.dependencies import Administrator, ContainerDep, CurrentUser

router = APIRouter(prefix="/api/v1", tags=["workspace"])


@router.get("/workspace", response_model=WorkspaceView)
def workspace(user: CurrentUser) -> WorkspaceView:
    return WorkspaceView(
        id=user.workspace_id,
        name=user.workspace_name,
        source=user.source,
        organization=user.organization,
        generation=user.generation,
    )


@router.get("/workspace/members", response_model=list[MemberView])
def members(user: Administrator, container: ContainerDep) -> list[MemberView]:
    return container.workspaces.members(user)


@router.delete("/workspace/members/{member_id}", response_model=OperationView)
def remove_member(
    member_id: str, user: Administrator, container: ContainerDep
) -> OperationView:
    container.workspaces.remove(user, member_id)
    return OperationView(status="removed")


@router.post("/workspace/invitations", response_model=InvitationLink, status_code=201)
def invite(
    body: InviteInput, user: Administrator, container: ContainerDep
) -> InvitationLink:
    return container.workspaces.invite(
        user, body.email, body.role, body.directory_subject
    )


@router.get("/workspace/invitations", response_model=list[InvitationView])
def invitations(user: Administrator, container: ContainerDep) -> list[InvitationView]:
    return container.workspaces.invitations(user)


@router.delete("/workspace/invitations/{invitation_id}", response_model=OperationView)
def revoke(
    invitation_id: str, user: Administrator, container: ContainerDep
) -> OperationView:
    container.workspaces.revoke(user, invitation_id)
    return OperationView(status="revoked")
