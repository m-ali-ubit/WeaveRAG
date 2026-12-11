import pytest
from app.models.records import OutboxEvent
from app.operations.outbox import dispatch_pending


def test_failed_publish_leaves_event_available_for_redelivery():
    class Store:
        pending = [OutboxEvent("e", "job")]

        def pending_events(self, limit):
            return self.pending

        def mark_dispatched(self, event_id):
            self.pending = []

    store = Store()

    def failed_publish(job):
        raise ConnectionError("broker unavailable")

    with pytest.raises(ConnectionError):
        dispatch_pending(store, failed_publish)
    assert store.pending == [OutboxEvent("e", "job")]
    delivered = []
    dispatch_pending(store, delivered.append)
    assert delivered == ["job"]
    assert store.pending == []
