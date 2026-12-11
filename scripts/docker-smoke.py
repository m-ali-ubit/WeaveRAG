"""Run inside the API container: exercise nginx, PostgreSQL, Redis, beat and worker."""

import json
import os
import time
import uuid

import httpx

origin = os.environ["WEAVERAG_PUBLIC_ORIGIN"]
with httpx.Client(base_url="http://web:8080", headers={"Origin": origin}, timeout=30) as client:
    page = client.get("/")
    page.raise_for_status()
    assert '<div id="root">' in page.text, "Frontend HTML missing"
    assert client.get("/healthz").text.strip() == "ok"
    ready = client.get("/api/v1/health/ready")
    ready.raise_for_status()
    assert ready.json()["status"] == "ready"
    login = client.post("/api/v1/dev/login", json={"subject": "alice"})
    login.raise_for_status()
    client.headers["X-CSRF-Token"] = login.json()["csrf_token"]
    grants = client.get("/api/v1/source-grants")
    grants.raise_for_status()
    grant = next(g for g in grants.json() if g["active"] and g["selected"])
    job = client.post(f'/api/v1/source-grants/{grant["id"]}/sync')
    job.raise_for_status()
    job_id = job.json()["job_id"]
    # Do not call the demo's synchronous /dev/jobs/.../run shortcut.
    # Completion here requires the scheduled outbox dispatcher and Redis worker.
    deadline = time.monotonic() + 90
    while True:
        status = client.get(f'/api/v1/source-grants/{grant["id"]}/sync-status')
        status.raise_for_status()
        state = next(j["state"] for j in status.json() if j["id"] == job_id)
        if state == "completed":
            break
        assert state not in {"failed", "cancelled"}, f"Background sync ended: {state}"
        assert time.monotonic() < deadline, "Scheduler/worker did not complete sync"
        time.sleep(1)
    conversation = client.post("/api/v1/conversations", json={"title": "Docker smoke"})
    conversation.raise_for_status()
    conversation_id = conversation.json()["id"]
    try:
        request = client.post(
            f"/api/v1/conversations/{conversation_id}/requests",
            json={"question": "What are our core working hours?", "client_request_id": str(uuid.uuid4())},
        )
        request.raise_for_status()
        answer = None
        with client.stream("GET", request.json()["events_path"]) as events:
            events.raise_for_status()
            assert "text/event-stream" in events.headers["content-type"]
            event_name = ""
            for line in events.iter_lines():
                if line.startswith("event:"):
                    event_name = line.partition(":")[2].strip()
                elif line.startswith("data:") and event_name == "completed":
                    answer = json.loads(line.partition(":")[2].strip())
                    break
        assert answer and answer["citations"], "SSE completed answer/evidence missing"
        citation = client.get(f'/api/v1/citations/{answer["citations"][0]["id"]}')
        citation.raise_for_status()
        assert citation.json()["excerpt"]
    finally:
        client.delete(f"/api/v1/conversations/{conversation_id}").raise_for_status()
    client.post("/api/v1/logout").raise_for_status()
print("Docker smoke passed: frontend/proxy, API, PostgreSQL, Redis, scheduler/worker, SSE and citation.")
