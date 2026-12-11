import hashlib
import time

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.db.credentials import save_credential
from app.db.identity import principal
from app.db.models import (
    Connection,
    Credential,
    Document,
    Edge,
    Grant,
    Invitation,
    OAuthTransaction,
    User,
    Workspace,
)
from app.db.workspaces import SqlWorkspaceRepository, lock_workspace
from app.models.api import WorkspaceView
from app.models.errors import ApplicationError, ResourceUnavailable
from app.models.identity import Principal
from app.models.oauth import OAuthContext
from app.models.workspaces import VerifiedIdentity
from app.operations.sessions import token_hash


class SqlOAuthRepository:
    def __init__(self, sessions: sessionmaker[Session], settings: Settings) -> None:
        self.sessions, self.settings = sessions, settings

    def workspace(self, workspace_id: str) -> WorkspaceView:
        with self.sessions() as db:
            row = db.get(Workspace, workspace_id)
            if not row:
                raise ResourceUnavailable
            return WorkspaceView(
                id=row.id,
                name=row.name,
                source=row.source,
                organization=row.organization,
                generation=row.generation,
            )

    def begin(self, state: str, browser: str, context: OAuthContext) -> None:
        with self.sessions.begin() as db:
            row = lock_workspace(db, context.workspace.id)
            if row.generation != context.workspace.generation:
                raise ApplicationError(409, "Workspace source changed; restart sign-in")
            if context.intent == "admin":
                actor = db.get(User, context.owner_id)
                if (
                    not actor
                    or not actor.active
                    or actor.role != "admin"
                    or actor.workspace_id != row.id
                ):
                    raise ApplicationError(
                        403, "Administrator membership is no longer active"
                    )
            db.add(
                OAuthTransaction(
                    state_hash=token_hash(state),
                    workspace_id=row.id,
                    generation=row.generation,
                    intent=context.intent,
                    owner_id=context.owner_id,
                    invitation_hash=context.invitation_hash,
                    browser_hash=token_hash(browser),
                    verifier=context.verifier,
                    nonce=context.nonce,
                    expires_at=time.time() + 600,
                )
            )

    def consume(self, state: str, browser: str, now: float) -> OAuthContext:
        with self.sessions.begin() as db:
            row = db.get(OAuthTransaction, token_hash(state))
            if (
                not row
                or row.consumed
                or row.expires_at <= now
                or row.browser_hash != token_hash(browser)
            ):
                raise ApplicationError(
                    401, "Sign-in transaction expired or does not match this browser"
                )
            workspace = lock_workspace(db, row.workspace_id)
            if workspace.generation != row.generation:
                raise ApplicationError(401, "Workspace source changed; restart sign-in")
            changed = db.execute(
                update(OAuthTransaction)
                .where(
                    OAuthTransaction.state_hash == row.state_hash,
                    OAuthTransaction.consumed.is_(False),
                )
                .values(consumed=True)
            )
            if not changed.rowcount:
                raise ApplicationError(401, "Sign-in transaction was already used")
            return OAuthContext(
                WorkspaceView(
                    id=workspace.id,
                    name=workspace.name,
                    source=workspace.source,
                    organization=workspace.organization,
                    generation=workspace.generation,
                ),
                row.intent,
                row.owner_id,
                row.invitation_hash,
                row.verifier,
                row.nonce,
            )

    def complete(
        self, context: OAuthContext, identity: VerifiedIdentity, token: dict
    ) -> Principal:
        # Invitation acceptance and credential binding are separate transactions; acceptance creates no session.
        if context.invitation_hash:
            with self.sessions() as db:
                invitation = db.scalar(
                    select(Invitation).where(
                        Invitation.token_hash == context.invitation_hash
                    )
                )
                if (
                    not invitation
                    or invitation.workspace_id != context.workspace.id
                    or invitation.generation != context.workspace.generation
                ):
                    raise ApplicationError(
                        401, "Invitation does not belong to this sign-in transaction"
                    )
            accepted = SqlWorkspaceRepository(self.sessions).accept(
                context.invitation_hash, identity, time.time()
            )
            owner_id = accepted.id
        else:
            key = hashlib.sha256(
                f"{context.workspace.id}\0{context.workspace.generation}\0{identity.issuer}\0{identity.subject}".encode()
            ).hexdigest()
            with self.sessions() as db:
                user = db.scalar(
                    select(User).where(User.subject == key, User.active.is_(True))
                )
                if not user:
                    raise ApplicationError(
                        401, "Accept a workspace invitation before signing in"
                    )
                owner_id = user.id
        with self.sessions.begin() as db:
            workspace = lock_workspace(db, context.workspace.id)
            user = db.get(User, owner_id)
            if (
                workspace.generation != context.workspace.generation
                or not user
                or not user.active
                or user.workspace_id != workspace.id
                or identity.source != workspace.source
                or identity.organization.lower() != workspace.organization.lower()
                or (context.owner_id and context.owner_id != user.id)
            ):
                raise ApplicationError(
                    401, "Source identity no longer matches this workspace"
                )
            if context.intent == "admin" and user.role != "admin":
                raise ApplicationError(403, "Administrator access required")
            if user.credential_id:
                old = db.get(Credential, user.credential_id)
                if old:
                    old.active = False
            import secrets

            credential = save_credential(
                db,
                self.settings.encryption_key,
                workspace.id,
                user.id,
                f"member:{workspace.id}:{workspace.generation}:{user.id}:{secrets.token_hex(8)}",
                token,
            )
            user.credential_id = credential.id
            connection = (
                db.get(Connection, workspace.active_connection_id)
                if workspace.active_connection_id
                else None
            )
            if context.intent == "admin":
                if not connection:
                    connection = Connection(
                        workspace_id=workspace.id,
                        connector=workspace.source,
                        name=workspace.name,
                        namespace=workspace.organization,
                        active=True,
                    )
                    db.add(connection)
                    db.flush()
                    workspace.active_connection_id = connection.id
                connection.active = True
                if connection.credential_id:
                    db.get(Credential, connection.credential_id).active = False
                admin_credential = save_credential(
                    db,
                    self.settings.encryption_key,
                    workspace.id,
                    user.id,
                    f"connection:{workspace.id}:{workspace.generation}:{connection.id}:{secrets.token_hex(8)}",
                    token,
                )
                connection.credential_id = admin_credential.id
            if connection and connection.active:
                grant = db.scalar(
                    select(Grant).where(
                        Grant.user_id == user.id, Grant.connection_id == connection.id
                    )
                )
                if not grant:
                    grant = Grant(user_id=user.id, connection_id=connection.id)
                    db.add(grant)
                    db.flush()
                else:
                    grant.active, grant.selected = True, True
                    grant.generation += 1
                # Discovery edges are hints, never permission grants.
                for doc_id in db.scalars(
                    select(Document.id).where(Document.connection_id == connection.id)
                ):
                    if not db.scalar(
                        select(Edge.id).where(
                            Edge.grant_id == grant.id, Edge.document_id == doc_id
                        )
                    ):
                        db.add(Edge(grant_id=grant.id, document_id=doc_id))
            return principal(user, workspace)
