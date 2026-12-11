import secrets
import time
from urllib.parse import urlencode

from app.models.connections import (
    ConnectionInput,
    ConnectionView,
    SwitchInput,
    SyncResult,
)
from app.models.identity import Principal
from app.models.workspaces import InvitationLink
from app.operations.credentials import TokenOperations
from app.operations.sessions import token_hash
from app.operations.workspaces import WorkspaceOperations
from app.ports.connections import ConnectionRepository, DocumentSource


class ConnectionOperations:
    def __init__(
        self,
        repository: ConnectionRepository,
        tokens: TokenOperations,
        sources: dict[str, DocumentSource],
        workspaces: WorkspaceOperations,
    ) -> None:
        self.repository, self.tokens, self.sources, self.workspaces = (
            repository,
            tokens,
            sources,
            workspaces,
        )

    def view(self, principal: Principal) -> ConnectionView:
        return self.repository.view(principal)

    def configure(self, principal: Principal, input: ConnectionInput) -> ConnectionView:
        self.workspaces.admin(principal)
        context = self.repository.context(principal.id, admin=True, require_roots=False)
        self.sources[context["source"]].validate_roots(
            self.tokens.token(context), input.roots
        )
        self.repository.configure(principal, input)
        return self.view(principal)

    def disconnect(self, principal: Principal) -> None:
        self.workspaces.admin(principal)
        self.repository.disconnect(principal)

    def switch(self, principal: Principal, input: SwitchInput) -> InvitationLink:
        self.workspaces.admin(principal)
        token = secrets.token_urlsafe(32)
        invitation = self.repository.switch(
            principal, input, token_hash(token), time.time() + 7 * 86400
        )
        return InvitationLink(
            **invitation.model_dump(),
            link=f"{self.workspaces.public_origin}/?{urlencode({'invite': token, 'workspace': principal.workspace_id})}",
        )

    def sync(self, principal: Principal) -> SyncResult:
        self.workspaces.admin(principal)
        context = self.repository.context(principal.id, admin=True)
        documents, skipped = self.sources[context["source"]].discover(
            self.tokens.token(context), context["roots"]
        )
        count = self.repository.apply(context, documents)
        return SyncResult(
            indexed=count,
            skipped=skipped,
            warnings=(
                ["Unsupported or oversized document formats were skipped."]
                if skipped
                else []
            ),
        )
