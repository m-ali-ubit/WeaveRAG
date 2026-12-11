"""Celery transport entrypoints; business workflows use the shared composition."""

import os

from celery import Celery

from app.composition import worker_container
from app.config import Settings
from app.operations.outbox import dispatch_pending

celery = Celery(
    "weaverag", broker=os.getenv("WEAVERAG_REDIS_URL", "redis://localhost:6379/0")
)
celery.conf.update(
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_serializer="json",
    accept_content=["json"],
    worker_prefetch_multiplier=1,
    beat_schedule={"outbox": {"task": "weaverag.dispatch", "schedule": 5.0}},
)


@celery.task(
    name="weaverag.sync",
    autoretry_for=(ConnectionError,),
    retry_backoff=True,
    max_retries=3,
)
def sync(job_id: str) -> None:
    with worker_container(Settings()) as container:
        container.ingestion.reconcile_job(job_id)


@celery.task(name="weaverag.dispatch")
def dispatch() -> None:
    with worker_container(Settings()) as container:
        dispatch_pending(container.outbox, sync.delay)
