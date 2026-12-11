from __future__ import annotations

import json
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db.credentials import save_credential, vault_for
from app.db.models import (
    ChatRequest,
    Credential,
    ProviderConfiguration,
    User,
    Workspace,
)
from app.db.workspaces import lock_workspace, require_current_admin
from app.models.errors import ApplicationError, ResourceUnavailable
from app.models.identity import Principal
from app.models.provider_settings import ProviderInput, ProviderSnapshot, ProviderView


def provider_view(row: ProviderConfiguration, active_id: str | None) -> ProviderView:
    return ProviderView(
        id=row.id,
        provider=row.provider,
        name=row.name,
        model=row.model,
        active=row.id == active_id,
        version=row.version,
    )


def own_provider(
    db: Session, workspace_id: str, configuration_id: str
) -> ProviderConfiguration:
    row = db.get(ProviderConfiguration, configuration_id)
    if not row or row.deleted or row.workspace_id != workspace_id:
        raise ResourceUnavailable
    return row


class SqlProviderSettingsRepository:
    def __init__(self, sessions: sessionmaker[Session], key: str) -> None:
        self.sessions, self.key = sessions, key

    def list(self, workspace_id: str) -> list[ProviderView]:
        with self.sessions() as db:
            workspace = db.get(Workspace, workspace_id)
            return [
                provider_view(p, workspace.active_provider_id)
                for p in db.scalars(
                    select(ProviderConfiguration).where(
                        ProviderConfiguration.workspace_id == workspace_id,
                        ProviderConfiguration.deleted.is_(False),
                    )
                )
            ]

    def create(self, actor: Principal, input: ProviderInput) -> ProviderView:
        workspace_id = actor.workspace_id
        with self.sessions.begin() as db:
            workspace = lock_workspace(db, workspace_id)
            require_current_admin(db, workspace, actor)
            credential = save_credential(
                db,
                self.key,
                workspace_id,
                None,
                f"provider:{workspace_id}:{secrets.token_hex(16)}",
                {"api_key": input.api_key.get_secret_value()},
            )
            row = ProviderConfiguration(
                workspace_id=workspace_id,
                provider=input.provider,
                name=input.name,
                model=input.model,
                credential_id=credential.id,
            )
            db.add(row)
            db.flush()
            return provider_view(row, workspace.active_provider_id)

    def activate(self, actor: Principal, configuration_id: str) -> ProviderView:
        workspace_id = actor.workspace_id
        with self.sessions.begin() as db:
            workspace = lock_workspace(db, workspace_id)
            require_current_admin(db, workspace, actor)
            row = own_provider(db, workspace_id, configuration_id)
            if not db.get(Credential, row.credential_id).active:
                raise ApplicationError(409, "Provider credential is unavailable")
            workspace.active_provider_id = row.id
            return provider_view(row, row.id)

    def delete(self, actor: Principal, configuration_id: str) -> None:
        workspace_id = actor.workspace_id
        with self.sessions.begin() as db:
            workspace = lock_workspace(db, workspace_id)
            require_current_admin(db, workspace, actor)
            row = own_provider(db, workspace_id, configuration_id)
            if workspace.active_provider_id == row.id:
                workspace.active_provider_id = None
            row.deleted = True
            row.version += 1
            db.get(Credential, row.credential_id).active = False

    def rotate(
        self, actor: Principal, configuration_id: str, api_key: str
    ) -> ProviderView:
        workspace_id = actor.workspace_id
        with self.sessions.begin() as db:
            workspace = lock_workspace(db, workspace_id)
            require_current_admin(db, workspace, actor)
            row = own_provider(db, workspace_id, configuration_id)
            db.get(Credential, row.credential_id).active = False
            credential = save_credential(
                db,
                self.key,
                workspace_id,
                None,
                f"provider:{workspace_id}:{secrets.token_hex(16)}",
                {"api_key": api_key},
            )
            row.credential_id = credential.id
            row.version += 1
            return provider_view(row, workspace.active_provider_id)

    def for_request(self, request_id: str) -> ProviderSnapshot | None:
        with self.sessions() as db:
            request = db.get(ChatRequest, request_id)
            if not request:
                raise ResourceUnavailable
            user = db.get(User, request.owner_id)
            workspace = db.get(Workspace, user.workspace_id)
            if workspace.source == "demo":
                return None
            if (
                not user.active
                or request.workspace_generation != workspace.generation
                or not request.provider_id
            ):
                raise ApplicationError(
                    409, "Request configuration is no longer available"
                )
            row = own_provider(db, workspace.id, request.provider_id)
            credential = db.get(Credential, row.credential_id)
            if (
                row.version != request.provider_version
                or not credential.active
                or credential.workspace_id != workspace.id
            ):
                raise ApplicationError(
                    409, "Provider configuration changed; retry the request"
                )
            try:
                api_key = json.loads(
                    vault_for(self.key).decrypt(
                        credential.ciphertext, credential.purpose
                    )
                )["api_key"]
            except Exception:
                raise ApplicationError(
                    503, "Provider credential could not be read"
                ) from None
            return ProviderSnapshot(
                row.id, workspace.id, row.provider, row.model, row.version, api_key
            )

    def valid(self, snapshot: ProviderSnapshot) -> bool:
        with self.sessions() as db:
            row = db.get(ProviderConfiguration, snapshot.id)
            credential = db.get(Credential, row.credential_id) if row else None
            return bool(
                row
                and not row.deleted
                and row.workspace_id == snapshot.workspace_id
                and row.version == snapshot.version
                and credential
                and credential.active
            )
