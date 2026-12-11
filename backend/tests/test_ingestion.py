import pytest
from app.ingestion import chunk_text, run_sync
from app.persistence import Chunk, Grant, Outbox, Revision, SyncJob
from conftest import login
from sqlalchemy import func, select


def test_deterministic_chunking_and_bounds():
    text = " ".join(str(i) for i in range(400))
    chunks = chunk_text(text)
    assert chunks == chunk_text(text)
    assert all(len(c.split()) <= 120 for c in chunks)
    assert chunks[0].split()[-20:] == chunks[1].split()[:20]
    assert chunks[-1].split()[-1] == "399"
    with pytest.raises(ValueError):
        chunk_text(text, size=20, overlap=20)


def test_outbox_and_idempotent_redelivery(instance):
    _, client, sessions = instance
    login(client)
    grant = client.get("/api/v1/source-grants").json()[0]
    job = client.post(f"/api/v1/source-grants/{grant['id']}/sync").json()
    with sessions() as db:
        assert db.scalar(select(Outbox).where(Outbox.job_id == job["job_id"]))
        before = db.scalar(select(func.count(Chunk.id)))
    run_sync(sessions, job["job_id"])
    run_sync(sessions, job["job_id"])
    with sessions() as db:
        assert db.get(SyncJob, job["job_id"]).state == "completed"
        assert db.scalar(select(func.count(Chunk.id))) == before
        assert db.scalar(select(func.count(Revision.id))) == 4


def test_disconnect_race_cancels_old_job(instance):
    _, client, sessions = instance
    login(client)
    grant = client.get("/api/v1/source-grants").json()[0]
    job = client.post(f"/api/v1/source-grants/{grant['id']}/sync").json()
    client.post(f"/api/v1/source-grants/{grant['id']}/disconnect")
    run_sync(sessions, job["job_id"])
    with sessions() as db:
        assert db.get(SyncJob, job["job_id"]).state == "cancelled"
        assert not db.get(Grant, grant["id"]).active


def test_reconnect_enqueues_current_generation_job(instance):
    _, client, sessions = instance
    login(client)
    grant = client.get("/api/v1/source-grants").json()[0]
    path = f"/api/v1/source-grants/{grant['id']}/sync"
    old = client.post(path).json()["job_id"]
    assert (
        client.post(f"/api/v1/source-grants/{grant['id']}/disconnect").status_code
        == 200
    )
    assert client.post("/api/v1/source-grants/demo/authorize").status_code == 200
    fresh = client.post(path).json()["job_id"]
    assert fresh != old
    assert client.post(path).json()["job_id"] == fresh
    run_sync(sessions, old)
    run_sync(sessions, fresh)
    with sessions() as db:
        assert db.get(SyncJob, old).state == "cancelled"
        assert db.get(SyncJob, fresh).state == "completed"
        assert (
            len(list(db.scalars(select(Outbox).where(Outbox.job_id.in_([old, fresh])))))
            == 2
        )
