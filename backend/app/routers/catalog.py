from fastapi import APIRouter

from app.models.api import ModelView, SourceView
from app.operations.catalog import CATALOG
from app.routers.dependencies import ContainerDep, CurrentUser

router = APIRouter(prefix="/api/v1/catalog", tags=["catalog"])


@router.get("/sources", response_model=list[SourceView])
def sources(user: CurrentUser, container: ContainerDep) -> list[SourceView]:
    if user.source != "demo":
        state = container.connections.view(user)
        return [
            SourceView(
                id=user.source,
                name=(
                    "Google Drive"
                    if user.source == "google_drive"
                    else "SharePoint Online"
                ),
                eligible=True,
                status=state.status,
                reason="Delegated member permission checks apply.",
            )
        ]
    return [
        SourceView(
            **{
                **item,
                **(
                    {
                        "status": "client_workspace_required",
                        "reason": "Provision a client workspace and connect its source account.",
                    }
                    if item["id"] != "demo"
                    else {}
                ),
            }
        )
        for item in CATALOG
    ]


@router.get("/models", response_model=list[ModelView])
def models(user: CurrentUser, container: ContainerDep) -> list[ModelView]:
    return container.provider_settings.models(user)
