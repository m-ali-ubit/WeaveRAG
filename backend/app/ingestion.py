"""Compatibility helpers for fixture-oriented scripts and existing tests."""

from sqlalchemy.orm import Session, sessionmaker

from app.adapters.fixtures import FIXTURES as FIXTURES
from app.db.ingestion import SqlIngestionRepository, activate_prepared
from app.db.ingestion import new_sync as new_sync
from app.db.models import Connection, Document
from app.operations.ingestion import IngestionOperations, prepare_document
from app.operations.ingestion import chunk_text as chunk_text


def activate_fixture(
    db: Session, connection: Connection, external_id: str, title: str, text: str
) -> Document:
    return activate_prepared(db, connection, prepare_document(external_id, title, text))


def workflow(sessions: sessionmaker[Session]) -> IngestionOperations:
    return IngestionOperations(
        SqlIngestionRepository(sessions),
        tuple(
            prepare_document(external_id, title, text, frozenset(readers))
            for external_id, title, text, readers in FIXTURES
        ),
    )


def run_sync(sessions: sessionmaker[Session], job_id: str) -> None:
    workflow(sessions).reconcile_job(job_id)


def seed_demo(sessions: sessionmaker[Session]) -> None:
    workflow(sessions).seed()
