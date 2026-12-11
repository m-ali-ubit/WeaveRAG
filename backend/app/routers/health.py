from fastapi import APIRouter

from app.models.api import OperationView
from app.routers.dependencies import ContainerDep

router = APIRouter(prefix="/api/v1/health", tags=["health"])


@router.get("/live", response_model=OperationView)
def live() -> OperationView:
    return OperationView(status="ok")


@router.get("/ready", response_model=OperationView)
def ready(container: ContainerDep) -> OperationView:
    container.identity.check_ready()
    return OperationView(status="ready")
