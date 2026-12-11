import secrets
import time
from urllib.parse import urlencode

from app.models.errors import ApplicationError
from app.models.identity import Principal
from app.models.workspaces import (
    InvitationLink,
    InvitationView,
    MemberView,
    VerifiedIdentity,
)
from app.operations.sessions import token_hash
from app.ports.workspaces import WorkspaceRepository


class WorkspaceOperations:
    def __init__(self, repository: WorkspaceRepository, public_origin: str) -> None:
        self.repository, self.public_origin = repository, public_origin

    @staticmethod
    def admin(principal: Principal) -> None:
        if not principal.active or principal.role != "admin":
            raise ApplicationError(403, "Administrator access required")

    def invite(
        self,
        principal: Principal,
        email: str,
        role: str,
        directory_subject: str | None = None,
    ) -> InvitationLink:
        self.admin(principal)
        return self.create_invitation(
            principal.workspace_id, email, role, directory_subject, principal
        )

    def create_invitation(
        self,
        workspace_id: str,
        email: str,
        role: str,
        directory_subject: str | None = None,
        actor: Principal | None = None,
    ) -> InvitationLink:
        token = secrets.token_urlsafe(32)
        row = self.repository.invitation(
            workspace_id,
            email.lower(),
            role,
            token_hash(token),
            time.time() + 7 * 86400,
            directory_subject,
            actor,
        )
        return InvitationLink(
            **row.model_dump(),
            link=f"{self.public_origin}/?{urlencode({'invite': token, 'workspace': workspace_id})}",
        )

    def accept(self, token: str, identity: VerifiedIdentity) -> Principal:
        return self.repository.accept(token_hash(token), identity, time.time())

    def members(self, principal: Principal) -> list[MemberView]:
        self.admin(principal)
        return self.repository.members(principal.workspace_id)

    def invitations(self, principal: Principal) -> list[InvitationView]:
        self.admin(principal)
        return self.repository.invitations(principal.workspace_id)

    def remove(self, principal: Principal, member_id: str) -> None:
        self.admin(principal)
        self.repository.remove(principal, member_id)

    def revoke(self, principal: Principal, invitation_id: str) -> None:
        self.admin(principal)
        self.repository.revoke(principal, invitation_id)
