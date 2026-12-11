from __future__ import annotations

from app.models.api import ModelView
from app.models.errors import ApplicationError
from app.models.identity import Principal
from app.models.provider_settings import ProviderInput, ProviderView
from app.operations.workspaces import WorkspaceOperations
from app.ports.provider_settings import ProviderSettingsRepository


class ProviderSettingsOperations:
    def __init__(
        self, repository: ProviderSettingsRepository, models: dict[str, list[str]]
    ) -> None:
        self.repository, self.approved_models = repository, models

    def list(self, principal: Principal) -> list[ProviderView]:
        WorkspaceOperations.admin(principal)
        return self.repository.list(principal.workspace_id)

    def create(self, principal: Principal, input: ProviderInput) -> ProviderView:
        WorkspaceOperations.admin(principal)
        if input.model not in self.approved_models.get(input.provider, []):
            raise ApplicationError(422, "This model is not approved by the operator")
        return self.repository.create(principal, input)

    def activate(self, principal: Principal, configuration_id: str) -> ProviderView:
        WorkspaceOperations.admin(principal)
        return self.repository.activate(principal, configuration_id)

    def delete(self, principal: Principal, configuration_id: str) -> None:
        WorkspaceOperations.admin(principal)
        self.repository.delete(principal, configuration_id)

    def rotate(
        self, principal: Principal, configuration_id: str, api_key: str
    ) -> ProviderView:
        WorkspaceOperations.admin(principal)
        return self.repository.rotate(principal, configuration_id, api_key)

    def models(self, principal: Principal) -> list[ModelView]:
        if principal.source == "demo":
            return [
                ModelView(
                    id="demo-extractive",
                    name="Demo · Evidence excerpts",
                    provider="demo",
                    development_only=True,
                )
            ]
        active = [p for p in self.repository.list(principal.workspace_id) if p.active]
        return [
            ModelView(
                id="active",
                name=p.name + " · " + p.model,
                provider=p.provider,
                development_only=False,
            )
            for p in active
        ]
