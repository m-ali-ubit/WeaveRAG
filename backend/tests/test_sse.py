import json

from conftest import login
from test_security import ask


def frames(text):
    result = []
    for frame in text.replace("\r\n", "\n").split("\n\n"):
        lines = frame.splitlines()
        event = next((line[7:] for line in lines if line.startswith("event: ")), None)
        data = "\n".join(line[6:] for line in lines if line.startswith("data: "))
        if event:
            result.append((event, json.loads(data)))
    return result


def test_native_events_preserve_named_json_wire_contract(instance):
    _, client, _ = instance
    login(client)
    _, chat, response = ask(client)
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["x-accel-buffering"] == "no"
    assert response.headers["cache-control"] == "no-store"
    events = frames(response.text)
    assert [name for name, _ in events] == ["started", "stage", "completed"]
    assert events[0][1] == {"request_id": chat["request_id"]}
    assert events[1][1] == {"stage": "Checking access and preparing evidence"}
    assert "answer_markdown" not in events[0][1]
    assert events[2][1]["citations"]
    replay = frames(client.get(chat["events_path"]).text)
    assert replay[-1] == events[-1]


def test_cancelled_stream_does_not_generate_answer(instance):
    _, client, _ = instance
    login(client)
    conversation = client.post("/api/v1/conversations", json={}).json()["id"]
    from uuid import uuid4

    queued = client.post(
        f"/api/v1/conversations/{conversation}/requests",
        json={"question": "purchasing", "client_request_id": str(uuid4())},
    ).json()
    assert (
        client.post(f"/api/v1/chat-requests/{queued['request_id']}/cancel").status_code
        == 200
    )
    assert [name for name, _ in frames(client.get(queued["events_path"]).text)] == [
        "started",
        "stage",
        "cancelled",
    ]
