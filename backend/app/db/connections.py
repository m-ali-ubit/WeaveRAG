from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session, sessionmaker

from app.db.ingestion import activate_prepared
from app.db.models import (
    ChatRequest,
    Connection,
    Credential,
    Document,
    Edge,
    Grant,
    Invitation,
    OAuthTransaction,
    SessionToken,
    SyncJob,
    User,
    Workspace,
)
from app.db.workspaces import invitation_view, lock_workspace, require_current_admin
from app.models.connections import (
    ConnectionInput,
    ConnectionView,
    SourceDocument,
    SwitchInput,
)
from app.models.errors import ApplicationError
from app.models.identity import Principal
from app.models.workspaces import InvitationView
from app.operations.ingestion import prepare_document


class SqlConnectionRepository:
    def __init__(self, sessions: sessionmaker[Session], key: str) -> None:
        self.sessions, self.key = sessions, key

    def view(self, principal: Principal) -> ConnectionView:
        with self.sessions() as db:
            workspace = db.get(Workspace, principal.workspace_id)
            row = (
                db.get(Connection, workspace.active_connection_id)
                if workspace.active_connection_id
                else None
            )
            user = db.get(User, principal.id)
            return ConnectionView(
                id=row.id if row else None,
                source=workspace.source,
                name=workspace.name,
                status="connected" if row and row.active else "disconnected",
                roots=row.roots if row else [],
                generation=workspace.generation,
                identity_connected=bool(user.credential_id)
                or workspace.source == "demo",
            )

    def configure(self, actor: Principal, input: ConnectionInput) -> None:
        workspace_id = actor.workspace_id
        with self.sessions.begin() as db:
            workspace = lock_workspace(db, workspace_id)
            require_current_admin(db, workspace, actor)
            connection = (
                db.get(Connection, workspace.active_connection_id)
                if workspace.active_connection_id
                else None
            )
            if not connection or not connection.active or not connection.credential_id:
                raise ApplicationError(
                    409, "Connect the administrator source account first"
                )
            if connection.roots != input.roots:
                connection.roots = input.roots
                connection.scope_generation += 1
                db.execute(
                    update(Grant)
                    .where(Grant.connection_id == connection.id)
                    .values(generation=Grant.generation + 1)
                )
                db.execute(
                    update(Document)
                    .where(Document.connection_id == connection.id)
                    .values(tombstoned=True)
                )

    def disconnect(self, actor: Principal) -> None:
        workspace_id = actor.workspace_id
        with self.sessions.begin() as db:
            workspace = lock_workspace(db, workspace_id)
            require_current_admin(db, workspace, actor)
            if workspace.active_connection_id:
                connection = db.get(Connection, workspace.active_connection_id)
                connection.active = False
                connection.scope_generation += 1
                db.execute(
                    update(Grant)
                    .where(Grant.connection_id == connection.id)
                    .values(active=False, generation=Grant.generation + 1)
                )
                if connection.credential_id:
                    db.get(Credential, connection.credential_id).active = False

    def switch(
        self, actor: Principal, input: SwitchInput, token_hash: str, expires_at: float
    ) -> InvitationView:
        workspace_id = actor.workspace_id
        with self.sessions.begin() as db:
            workspace = lock_workspace(db, workspace_id)
            require_current_admin(db, workspace, actor)
            users = select(User.id).where(User.workspace_id == workspace_id)
            grants = select(Grant.id).where(Grant.user_id.in_(users))
            db.execute(
                update(SyncJob)
                .where(
                    SyncJob.grant_id.in_(grants),
                    SyncJob.state.in_(["pending", "running"]),
                )
                .values(state="cancelled")
            )
            db.execute(
                update(ChatRequest)
                .where(
                    ChatRequest.owner_id.in_(users),
                    ChatRequest.state.in_(["pending", "running"]),
                )
                .values(state="cancelled")
            )
            db.execute(
                update(Grant)
                .where(Grant.user_id.in_(users))
                .values(active=False, generation=Grant.generation + 1)
            )
            db.execute(delete(SessionToken).where(SessionToken.user_id.in_(users)))
            db.execute(
                update(User)
                .where(User.workspace_id == workspace_id)
                .values(active=False, credential_id=None)
            )
            db.execute(
                update(Connection)
                .where(Connection.workspace_id == workspace_id)
                .values(active=False, scope_generation=Connection.scope_generation + 1)
            )
            # AI keys remain usable; only member/connection OAuth credentials are revoked.
            db.execute(
                update(Credential)
                .where(
                    Credential.workspace_id == workspace_id,
                    ~Credential.purpose.startswith("provider:"),
                )
                .values(active=False)
            )
            db.execute(
                update(Invitation)
                .where(Invitation.workspace_id == workspace_id)
                .values(consumed=True)
            )
            db.execute(
                update(OAuthTransaction)
                .where(OAuthTransaction.workspace_id == workspace_id)
                .values(consumed=True)
            )
            workspace.active_connection_id = None
            workspace.source, workspace.organization = input.source, input.organization
            workspace.generation += 1

            invitation = Invitation(
                workspace_id=workspace_id,
                email=input.admin_email.lower(),
                role="admin",
                token_hash=token_hash,
                generation=workspace.generation,
                expires_at=expires_at,
                directory_subject=input.directory_subject,
            )
            db.add(invitation)
            db.flush()
            return invitation_view(invitation)

    def is_demo(self, user_id: str, connection_id: str) -> bool:
        with self.sessions() as db:
            user, connection = db.get(User, user_id), db.get(Connection, connection_id)
            return bool(
                user
                and connection
                and user.workspace_id == connection.workspace_id
                and connection.connector == "demo"
            )

    def context(
        self,
        user_id: str,
        connection_id: str | None = None,
        admin: bool = False,
        require_roots: bool = True,
    ) -> dict:
        with self.sessions() as db:
            user = db.get(User, user_id)
            if not user or not user.active:
                raise ApplicationError(401, "Workspace membership is unavailable")
            workspace = db.get(Workspace, user.workspace_id)
            connection = (
                db.get(Connection, workspace.active_connection_id)
                if workspace.active_connection_id
                else None
            )
            if (
                not connection
                or not connection.active
                or connection.workspace_id != workspace.id
                or (connection_id and connection_id != connection.id)
                or (admin and user.role != "admin")
            ):
                raise ApplicationError(403, "Source connection is unavailable")
            credential_id = connection.credential_id if admin else user.credential_id
            if not credential_id or (require_roots and not connection.roots):
                raise ApplicationError(
                    409, "Configure source roots and reconnect your source identity"
                )
            return {
                "workspace_id": workspace.id,
                "generation": workspace.generation,
                "source": workspace.source,
                "organization": workspace.organization,
                "connection_id": connection.id,
                "scope_generation": connection.scope_generation,
                "roots": list(connection.roots),
                "credential_id": credential_id,
                "user_id": user.id,
            }

    def apply(self, context: dict, documents: list[SourceDocument]) -> int:
        with self.sessions.begin() as db:
            workspace = lock_workspace(db, context["workspace_id"])
            connection = db.get(Connection, context["connection_id"])
            actor = db.get(User, context["user_id"])
            if (
                workspace.generation != context["generation"]
                or workspace.active_connection_id != connection.id
                or not connection.active
                or connection.scope_generation != context["scope_generation"]
                or not actor
                or not actor.active
                or actor.role != "admin"
                or connection.credential_id != context["credential_id"]
                or not db.get(Credential, context["credential_id"]).active
            ):
                raise ApplicationError(409, "Source changed during sync; restart sync")
            # Full bounded reconciliation is atomic: partial discovery never tombstones content.
            db.execute(
                update(Document)
                .where(Document.connection_id == connection.id)
                .values(tombstoned=True)
            )
            grants = list(
                db.scalars(
                    select(Grant)
                    .join(User, User.id == Grant.user_id)
                    .where(
                        Grant.connection_id == connection.id,
                        Grant.active.is_(True),
                        User.active.is_(True),
                        User.workspace_id == workspace.id,
                    )
                )
            )
            for document in documents:
                prepared = prepare_document(
                    document.external_id, document.title, document.text, frozenset()
                )
                row = activate_prepared(db, connection, prepared)
                row.title, row.source_url, row.scope_generation, row.tombstoned = (
                    document.title[:300],
                    document.source_url[:1000],
                    connection.scope_generation,
                    False,
                )
                for grant in grants:
                    if not db.scalar(
                        select(Edge.id).where(
                            Edge.grant_id == grant.id, Edge.document_id == row.id
                        )
                    ):
                        db.add(Edge(grant_id=grant.id, document_id=row.id))
            return len(documents)
