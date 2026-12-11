"""The container acceptance checker must prove queued work and detect failures."""

import json
import runpy
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "docker-smoke.py"


@pytest.mark.parametrize("job_state", ["completed", "failed"])
def test_container_smoke_requires_background_completion(job_state, monkeypatch):
    monkeypatch.setenv("WEAVERAG_PUBLIC_ORIGIN", "http://localhost:8080")
    paths = []
    polls = 0

    def handler(request):
        nonlocal polls
        path = request.url.path
        paths.append(path)
        if path == "/":
            return httpx.Response(200, text='<div id="root"></div>')
        if path == "/healthz":
            return httpx.Response(200, text="ok\n")
        if path == "/api/v1/health/ready":
            return httpx.Response(200, json={"status": "ready"})
        if path == "/api/v1/dev/login":
            return httpx.Response(200, json={"csrf_token": "csrf"})
        if path == "/api/v1/source-grants":
            return httpx.Response(
                200, json=[{"id": "g", "active": True, "selected": True}]
            )
        if path.endswith("/sync"):
            assert request.headers["x-csrf-token"] == "csrf"
            return httpx.Response(202, json={"job_id": "job"})
        if path.endswith("/sync-status"):
            polls += 1
            state = "pending" if polls == 1 else job_state
            return httpx.Response(200, json=[{"id": "job", "state": state}])
        if path == "/api/v1/conversations":
            return httpx.Response(201, json={"id": "conversation"})
        if path.endswith("/requests"):
            return httpx.Response(
                202, json={"events_path": "/api/v1/chat-requests/request/events"}
            )
        if path.endswith("/events"):
            answer = {"citations": [{"id": "citation"}]}
            return httpx.Response(
                200,
                headers={"content-type": "text/event-stream"},
                text=f"event: stage\ndata: {{}}\n\nevent: completed\ndata: {json.dumps(answer)}\n\n",
            )
        if path == "/api/v1/citations/citation":
            return httpx.Response(200, json={"excerpt": "Evidence"})
        if request.method == "DELETE" or path.endswith("/logout"):
            return httpx.Response(200, json={"status": "ok"})
        raise AssertionError(f"Unexpected endpoint {path}")

    real_client = httpx.Client
    with patch(
        "httpx.Client",
        side_effect=lambda **kw: real_client(
            transport=httpx.MockTransport(handler), **kw
        ),
    ):
        with patch("time.sleep"):
            if job_state == "failed":
                with pytest.raises(
                    AssertionError, match="Background sync ended: failed"
                ):
                    runpy.run_path(str(SCRIPT))
                assert "/api/v1/conversations" not in paths
            else:
                runpy.run_path(str(SCRIPT))
                assert "/api/v1/citations/citation" in paths
                assert "/api/v1/conversations/conversation" in paths
    assert polls == 2
    assert not any("/dev/jobs/" in path for path in paths)
