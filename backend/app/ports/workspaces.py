from typing import Protocol

from app.models.identity import Principal
from app.models.workspaces import InvitationView, MemberView, VerifiedIdentity


class WorkspaceRepository(Protocol):
    def provision(self, name: str, source: str, organization: str) -> str: ...
    def invitation(
        self,
        workspace_id: str,
        email: str,
        role: str,
        token_hash: str,
        expires_at: float,
        directory_subject: str | None = None,
        actor: Principal | None = None,
    ) -> InvitationView: ...
    def accept(
        self, token_hash: str, identity: VerifiedIdentity, now: float
    ) -> Principal: ...
    def members(self, workspace_id: str) -> list[MemberView]: ...
    def invitations(self, workspace_id: str) -> list[InvitationView]: ...
    def remove(self, actor: Principal, member_id: str) -> None: ...
    def revoke(self, actor: Principal, invitation_id: str) -> None: ...
