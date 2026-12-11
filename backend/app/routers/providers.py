from fastapi import APIRouter
from pydantic import BaseModel, Field, SecretStr

from app.models.api import OperationView
from app.models.provider_settings import ProviderInput, ProviderView
from app.routers.dependencies import Administrator, ContainerDep

router = APIRouter(
    prefix="/api/v1/workspace/providers", tags=["provider configuration"]
)


class RotateInput(BaseModel):
    api_key: SecretStr = Field(min_length=8, max_length=1000)


@router.get("", response_model=list[ProviderView])
def providers(user: Administrator, container: ContainerDep) -> list[ProviderView]:
    return container.provider_settings.list(user)


@router.post("", response_model=ProviderView, status_code=201)
def create(
    body: ProviderInput, user: Administrator, container: ContainerDep
) -> ProviderView:
    return container.provider_settings.create(user, body)


@router.get("/options", response_model=dict[str, list[str]])
def options(user: Administrator, container: ContainerDep) -> dict[str, list[str]]:
    return container.provider_settings.approved_models


@router.post("/{configuration_id}/activate", response_model=ProviderView)
def activate(
    configuration_id: str, user: Administrator, container: ContainerDep
) -> ProviderView:
    return container.provider_settings.activate(user, configuration_id)


@router.put("/{configuration_id}/credential", response_model=ProviderView)
def rotate(
    configuration_id: str,
    body: RotateInput,
    user: Administrator,
    container: ContainerDep,
) -> ProviderView:
    return container.provider_settings.rotate(
        user, configuration_id, body.api_key.get_secret_value()
    )


@router.delete("/{configuration_id}", response_model=OperationView)
def delete(
    configuration_id: str, user: Administrator, container: ContainerDep
) -> OperationView:
    container.provider_settings.delete(user, configuration_id)
    return OperationView(status="deleted")
