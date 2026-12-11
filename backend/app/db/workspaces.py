import hashlib

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session, sessionmaker

from app.db.identity import principal
from app.db.models import Credential, Grant, Invitation, SessionToken, User, Workspace
from app.models.errors import ApplicationError, ResourceUnavailable
from app.models.identity import Principal
from app.models.workspaces import InvitationView, MemberView, VerifiedIdentity


def lock_workspace(db: Session, workspace_id: str) -> Workspace:
    # UPDATE also serializes writers under SQLite; SELECT FOR UPDATE alone does not.
    changed = db.execute(
        update(Workspace)
        .where(Workspace.id == workspace_id)
        .values(generation=Workspace.generation)
    )
    if not changed.rowcount:
        raise ResourceUnavailable
    return db.get(Workspace, workspace_id)


def require_current_admin(db: Session, workspace: Workspace, actor: Principal) -> None:
    user = db.get(User, actor.id)
    if (
        not user
        or not user.active
        or user.role != "admin"
        or user.workspace_id != workspace.id
        or actor.workspace_id != workspace.id
        or actor.generation != workspace.generation
    ):
        raise ApplicationError(403, "Administrator membership is no longer active")


def invitation_view(row: Invitation) -> InvitationView:
    return InvitationView(
        id=row.id,
        email=row.email,
        role=row.role,
        expires_at=row.expires_at,
        consumed=row.consumed,
    )


class SqlWorkspaceRepository:
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self.sessions = sessions

    def provision(self, name: str, source: str, organization: str) -> str:
        with self.sessions.begin() as db:
            row = Workspace(name=name, source=source, organization=organization)
            db.add(row)
            db.flush()
            return row.id

    def invitation(
        self,
        workspace_id: str,
        email: str,
        role: str,
        token_hash: str,
        expires_at: float,
        directory_subject: str | None = None,
        actor: Principal | None = None,
    ) -> InvitationView:
        with self.sessions.begin() as db:
            workspace = lock_workspace(db, workspace_id)
            if actor is not None:
                require_current_admin(db, workspace, actor)
            if workspace.source == "sharepoint" and not directory_subject:
                raise ApplicationError(
                    422,
                    "Microsoft invitations require the member's directory object ID",
                )
            row = Invitation(
                workspace_id=workspace_id,
                email=email,
                role=role,
                token_hash=token_hash,
                generation=workspace.generation,
                expires_at=expires_at,
                directory_subject=directory_subject,
            )
            db.add(row)
            db.flush()
            return invitation_view(row)

    def accept(
        self, token_hash: str, identity: VerifiedIdentity, now: float
    ) -> Principal:
        with self.sessions.begin() as db:
            invitation = db.scalar(
                select(Invitation).where(Invitation.token_hash == token_hash)
            )
            if not invitation:
                raise ApplicationError(401, "Invitation is unavailable")
            workspace = lock_workspace(db, invitation.workspace_id)
            match = (
                identity.subject == invitation.directory_subject
                if workspace.source == "sharepoint"
                else (identity.email.lower() == invitation.email)
            )
            if (
                invitation.consumed
                or invitation.expires_at <= now
                or not match
                or invitation.generation != workspace.generation
                or identity.source != workspace.source
                or identity.organization.lower() != workspace.organization.lower()
            ):
                raise ApplicationError(
                    401, "Invitation does not match this account or has expired"
                )
            claimed = db.execute(
                update(Invitation)
                .where(Invitation.id == invitation.id, Invitation.consumed.is_(False))
                .values(consumed=True)
            )
            if not claimed.rowcount:
                raise ApplicationError(401, "Invitation was already accepted")
            key = hashlib.sha256(
                f"{workspace.id}\0{workspace.generation}\0{identity.issuer}\0{identity.subject}".encode()
            ).hexdigest()
            user = db.scalar(select(User).where(User.subject == key))
            if user and not user.active:
                raise ApplicationError(401, "Membership was removed")
            if not user:
                user = User(
                    workspace_id=workspace.id,
                    subject=key,
                    external_subject=identity.subject,
                    issuer=identity.issuer,
                    email=invitation.email,
                    name=identity.name[:100],
                    role=invitation.role,
                )
                db.add(user)
                db.flush()
            # Existing membership role cannot be elevated by accepting another invitation.
            return principal(user, workspace)

    def members(self, workspace_id: str) -> list[MemberView]:
        with self.sessions() as db:
            return [
                MemberView(
                    id=u.id, name=u.name, email=u.email, role=u.role, active=u.active
                )
                for u in db.scalars(
                    select(User)
                    .where(User.workspace_id == workspace_id)
                    .order_by(User.name)
                )
            ]

    def invitations(self, workspace_id: str) -> list[InvitationView]:
        with self.sessions() as db:
            return [
                invitation_view(i)
                for i in db.scalars(
                    select(Invitation)
                    .where(Invitation.workspace_id == workspace_id)
                    .order_by(Invitation.expires_at.desc())
                    .limit(100)
                )
            ]

    def remove(self, actor: Principal, member_id: str) -> None:
        workspace_id = actor.workspace_id
        with self.sessions.begin() as db:
            workspace = lock_workspace(db, workspace_id)
            require_current_admin(db, workspace, actor)
            user = db.get(User, member_id)
            if not user or user.workspace_id != workspace_id:
                raise ResourceUnavailable
            admins = db.scalar(
                select(func.count())
                .select_from(User)
                .where(
                    User.workspace_id == workspace_id,
                    User.role == "admin",
                    User.active.is_(True),
                )
            )
            if user.active and user.role == "admin" and admins <= 1:
                raise ApplicationError(409, "The last administrator cannot be removed")
            user.active = False
            db.execute(delete(SessionToken).where(SessionToken.user_id == user.id))
            db.execute(
                update(Grant)
                .where(Grant.user_id == user.id)
                .values(active=False, generation=Grant.generation + 1)
            )
            db.execute(
                update(Credential)
                .where(Credential.owner_id == user.id)
                .values(active=False)
            )

    def revoke(self, actor: Principal, invitation_id: str) -> None:
        workspace_id = actor.workspace_id
        with self.sessions.begin() as db:
            workspace = lock_workspace(db, workspace_id)
            require_current_admin(db, workspace, actor)
            row = db.get(Invitation, invitation_id)
            if not row or row.workspace_id != workspace_id:
                raise ResourceUnavailable
            row.consumed = True
