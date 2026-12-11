from collections.abc import Callable

from app.ports.ingestion import OutboxRepository


def dispatch_pending(
    repository: OutboxRepository, publish: Callable[[str], object]
) -> None:
    for event in repository.pending_events(100):
        publish(event.job_id)
        # Publish-before-mark permits redelivery; ingestion handles duplicates.
        repository.mark_dispatched(event.id)
