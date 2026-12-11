from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import Outbox
from app.models.records import OutboxEvent


class SqlOutboxRepository:
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self.sessions = sessions

    def pending_events(self, limit: int) -> list[OutboxEvent]:
        with self.sessions() as db:
            return [
                OutboxEvent(row.id, row.job_id)
                for row in db.scalars(
                    select(Outbox).where(Outbox.dispatched.is_(False)).limit(limit)
                )
            ]

    def mark_dispatched(self, event_id: str) -> None:
        with self.sessions.begin() as db:
            row = db.get(Outbox, event_id)
            if row:
                row.dispatched = True
