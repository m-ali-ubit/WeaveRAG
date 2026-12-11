from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db.audit import audit
from app.db.ingestion import new_sync
from app.db.models import Audit, Connection, Grant, Outbox, SyncJob, User
from app.models.api import AuditView, GrantView, JobView, SyncView
from app.models.errors import ApplicationError, ResourceUnavailable


def own_grant(db: Session, owner_id: str, grant_id: str) -> Grant:
    grant = db.get(Grant, grant_id)
    connection = db.get(Connection, grant.connection_id) if grant else None
    user = db.get(User, owner_id)
    if (
        not grant
        or grant.user_id != owner_id
        or not user
        or not user.active
        or not connection
        or connection.workspace_id != user.workspace_id
    ):
        raise ResourceUnavailable
    return grant


def job_view(job: SyncJob) -> JobView:
    return JobView(
        id=job.id, state=job.state, created_at=job.created_at, safe_error=job.safe_error
    )


def grant_view(grant: Grant, connection: Connection) -> GrantView:
    return GrantView(
        id=grant.id,
        connection_id=connection.id,
        name=connection.name,
        connector=connection.connector,
        active=grant.active,
        selected=grant.selected,
        generation=grant.generation,
    )


class SqlGrantRepository:
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self.sessions = sessions

    def list_owned(self, owner_id: str) -> list[GrantView]:
        with self.sessions() as db:
            return [
                grant_view(grant, connection)
                for grant, connection in db.execute(
                    select(Grant, Connection)
                    .join(Connection)
                    .join(User, User.id == Grant.user_id)
                    .where(
                        Grant.user_id == owner_id,
                        Connection.workspace_id == User.workspace_id,
                    )
                )
            ]

    def owned(self, owner_id: str, grant_id: str) -> GrantView:
        with self.sessions() as db:
            grant = own_grant(db, owner_id, grant_id)
            return grant_view(grant, db.get(Connection, grant.connection_id))

    def reconnect(self, owner_id: str) -> None:
        with self.sessions.begin() as db:
            connection = db.scalar(
                select(Connection).where(
                    Connection.connector == "demo",
                    Connection.workspace_id == db.get(User, owner_id).workspace_id,
                )
            )
            grant = (
                db.scalar(
                    select(Grant).where(
                        Grant.user_id == owner_id, Grant.connection_id == connection.id
                    )
                )
                if connection
                else None
            )
            if not grant:
                raise ResourceUnavailable
            if not grant.active:
                grant.active, grant.selected = True, True
                grant.generation += 1
                audit(db, owner_id, "grant.reconnect", grant.id)

    def disconnect(self, owner_id: str, grant_id: str) -> None:
        with self.sessions.begin() as db:
            grant = own_grant(db, owner_id, grant_id)
            grant.active = False
            grant.generation += 1
            audit(db, owner_id, "grant.disconnect", grant.id)

    def select_source(self, owner_id: str, grant_id: str, selected: bool) -> None:
        with self.sessions.begin() as db:
            grant = own_grant(db, owner_id, grant_id)
            if not grant.active:
                raise ApplicationError(409, "Reconnect the source first")
            grant.selected = selected
            audit(db, owner_id, "grant.selection", grant.id)

    def enqueue_sync_with_outbox(self, owner_id: str, grant_id: str) -> SyncView:
        with self.sessions.begin() as db:
            grant = own_grant(db, owner_id, grant_id)
            if not grant.active or not grant.selected:
                raise ApplicationError(409, "Select an active source first")
            job = new_sync(db, grant)
            if not db.scalar(select(Outbox).where(Outbox.job_id == job.id)):
                db.add(Outbox(job_id=job.id))
            audit(db, owner_id, "sync.enqueue", job.id)
            return SyncView(job_id=job.id, state=job.state)

    def sync_status(self, owner_id: str, grant_id: str) -> list[JobView]:
        with self.sessions() as db:
            own_grant(db, owner_id, grant_id)
            return [
                job_view(job)
                for job in db.scalars(
                    select(SyncJob)
                    .where(SyncJob.grant_id == grant_id)
                    .order_by(SyncJob.created_at.desc())
                    .limit(25)
                )
            ]

    def own_job(self, owner_id: str, job_id: str) -> None:
        with self.sessions() as db:
            job = db.get(SyncJob, job_id)
            if not job:
                raise ResourceUnavailable
            own_grant(db, owner_id, job.grant_id)

    def finish_demo_dispatch(self, job_id: str) -> None:
        with self.sessions.begin() as db:
            event = db.scalar(select(Outbox).where(Outbox.job_id == job_id))
            if event:
                event.dispatched = True

    def list_jobs(self, workspace_id: str) -> list[JobView]:
        with self.sessions() as db:
            return [
                job_view(job)
                for job in db.scalars(
                    select(SyncJob)
                    .join(Grant, Grant.id == SyncJob.grant_id)
                    .join(User, User.id == Grant.user_id)
                    .where(User.workspace_id == workspace_id)
                    .order_by(SyncJob.created_at.desc())
                    .limit(100)
                )
            ]

    def list_audits(self, workspace_id: str) -> list[AuditView]:
        with self.sessions() as db:
            return [
                AuditView(
                    id=row.id,
                    action=row.action,
                    object_id=row.object_id,
                    result=row.result,
                    created_at=row.created_at,
                )
                for row in db.scalars(
                    select(Audit)
                    .join(User, User.id == Audit.actor_id)
                    .where(User.workspace_id == workspace_id)
                    .order_by(Audit.created_at.desc())
                    .limit(100)
                )
            ]
