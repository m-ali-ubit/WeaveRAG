from fastapi import APIRouter
from pydantic import BaseModel

from app.models.api import WorkspaceView
from app.routers.dependencies import ContainerDep

router = APIRouter(prefix="/api/v1/auth", tags=["sign-in"])


class AuthOptions(BaseModel):
    mock_mode: bool
    workspace: WorkspaceView | None = None


@router.get("/options", response_model=AuthOptions)
def options(container: ContainerDep, workspace: str | None = None) -> AuthOptions:
    return AuthOptions(
        mock_mode=container.settings.mock_mode and not workspace,
        workspace=(
            container.oauth.repository.workspace(workspace) if workspace else None
        ),
    )
