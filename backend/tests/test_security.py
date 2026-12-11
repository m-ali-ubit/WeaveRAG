from uuid import uuid4

import pytest
from app.config import Settings
from app.domain import Answer, CitationRef
from app.persistence import (
    ChatRequest,
    Connection,
    Dependency,
    Document,
    Message,
    MockPermission,
    User,
)
from app.security import SecretVault
from conftest import login
from cryptography.fernet import Fernet, InvalidToken
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select


def ask(
    client,
    question="What is the purchasing approval process?",
    conversation=None,
    key=None,
):
    if not conversation:
        conversation = client.post("/api/v1/conversations", json={}).json()["id"]
    body = {"question": question, "client_request_id": key or str(uuid4())}
    response = client.post(f"/api/v1/conversations/{conversation}/requests", json=body)
    assert response.status_code == 202, response.text
    chat = response.json()
    events = client.get(chat["events_path"])
    return conversation, chat, events


def test_chat_history_citations_and_ownership(instance):
    app, client, sessions = instance
    login(client)
    conversation, chat, events = ask(client)
    assert "event: completed" in events.text
    assert "finance approval" in events.text
    history = client.get(f"/api/v1/conversations/{conversation}").json()
    answer = history["turns"][0]["answer"]
    citation = answer["citations"][0]["id"]
    assert client.get(f"/api/v1/citations/{citation}").status_code == 200
    with TestClient(app) as bob:
        login(bob, "bob")
        assert bob.get(f"/api/v1/conversations/{conversation}").status_code == 404
        assert bob.get(chat["events_path"]).status_code == 404
        assert bob.get(f"/api/v1/citations/{citation}").status_code == 404
        assert bob.delete(f"/api/v1/conversations/{conversation}").status_code == 404


def test_no_title_or_content_for_unprivileged_user_or_admin(instance):
    _, client, _ = instance
    for subject in ["bob", "admin"]:
        login(client, subject)
        _, _, events = ask(client, "What is the confidential expansion budget?")
        assert "$250,000" not in events.text
        assert "Confidential budget plan" not in events.text
        assert (
            "Confidential budget plan" not in client.get("/api/v1/dev/documents").text
        )


def test_revocation_blocks_history_citation_and_sse_replay(instance):
    _, client, sessions = instance
    login(client)
    conversation, chat, _ = ask(client, "What is the confidential expansion budget?")
    answer = client.get(f"/api/v1/conversations/{conversation}").json()["turns"][0][
        "answer"
    ]
    citation = answer["citations"][0]["id"]
    with sessions.begin() as db:
        doc = db.scalar(select(Document).where(Document.external_id == "budget"))
        user = db.scalar(select(User).where(User.subject == "alice"))
        permission = db.scalar(
            select(MockPermission).where(
                MockPermission.document_id == doc.id, MockPermission.user_id == user.id
            )
        )
        permission.decision = "deny"
    history = client.get(f"/api/v1/conversations/{conversation}")
    assert history.json()["turns"][0]["unavailable"]
    assert "$250,000" not in history.text
    assert client.get(f"/api/v1/citations/{citation}").status_code == 404
    replay = client.get(chat["events_path"])
    assert "SOURCE_ACCESS_UNAVAILABLE" in replay.text
    assert "$250,000" not in replay.text


def test_unknown_access_and_stale_edges_never_call_provider(instance):
    app, client, sessions = instance
    login(client)
    calls = []
    original = app.state.rag.provider.generate

    async def recording(question, evidence):
        calls.extend(evidence)
        return await original(question, evidence)

    app.state.rag.provider.generate = recording
    with sessions.begin() as db:
        for permission in db.scalars(select(MockPermission)):
            permission.decision = "unknown"
    _, _, events = ask(client)
    assert "insufficient_evidence" in events.text
    assert calls == []


def test_pre_provider_gate_blocks_access_changed_after_retrieval(instance):
    app, client, sessions = instance
    login(client)
    original = app.state.rag.candidate_evidence
    calls = []

    async def retrieve_then_revoke(*args):
        evidence = await original(*args)
        with sessions.begin() as db:
            for permission in db.scalars(select(MockPermission)):
                permission.decision = "deny"
        return evidence

    async def must_not_call(*args):
        calls.append(True)
        raise AssertionError

    app.state.rag.candidate_evidence = retrieve_then_revoke
    app.state.rag.provider.generate = must_not_call
    _, _, events = ask(client)
    assert "SOURCE_ACCESS_UNAVAILABLE" in events.text
    assert not calls


def test_access_lost_during_generation_discards_draft(instance):
    app, client, sessions = instance
    login(client)
    original = app.state.rag.provider.generate

    async def revoke(question, evidence):
        answer = await original(question, evidence)
        with sessions.begin() as db:
            for permission in db.scalars(select(MockPermission)):
                permission.decision = "deny"
        return answer

    app.state.rag.provider.generate = revoke
    _, _, events = ask(client)
    assert "SOURCE_ACCESS_UNAVAILABLE" in events.text
    assert "finance approval" not in events.text
    with sessions() as db:
        assert not db.scalar(select(Message))


def test_disconnect_and_reconnect_do_not_restore_old_history(instance):
    _, client, _ = instance
    login(client)
    conversation, _, _ = ask(client)
    grant = client.get("/api/v1/source-grants").json()[0]
    client.post(f"/api/v1/source-grants/{grant['id']}/disconnect")
    assert client.get(f"/api/v1/conversations/{conversation}").json()["turns"][0][
        "unavailable"
    ]
    client.post("/api/v1/source-grants/demo/authorize")
    assert client.get(f"/api/v1/conversations/{conversation}").json()["turns"][0][
        "unavailable"
    ]


def test_idempotency_and_cancel(instance):
    app, client, _ = instance
    login(client)
    calls = []
    original = app.state.rag.provider.generate

    async def recording(*args):
        calls.append(True)
        return await original(*args)

    app.state.rag.provider.generate = recording
    key = str(uuid4())
    conversation, chat, _ = ask(client, key=key)
    _, repeated, _ = ask(client, conversation=conversation, key=key)
    assert chat["request_id"] == repeated["request_id"]
    assert len(calls) == 1
    conflict = client.post(
        f"/api/v1/conversations/{conversation}/requests",
        json={"question": "different", "client_request_id": key},
    )
    assert conflict.status_code == 409
    queued = client.post(
        f"/api/v1/conversations/{conversation}/requests",
        json={"question": "Purchasing", "client_request_id": str(uuid4())},
    ).json()
    client.post(f"/api/v1/chat-requests/{queued['request_id']}/cancel")
    assert "event: cancelled" in client.get(queued["events_path"]).text
    assert len(calls) == 1


def test_full_lineage_includes_uncited_context(instance):
    app, client, sessions = instance
    login(client)

    async def first_only(question, evidence):
        assert len(evidence) >= 2
        return Answer(
            status="answered",
            coverage="partial",
            answer_markdown="Excerpt [E1]",
            citations=[CitationRef(evidence_id="E1")],
        )

    app.state.rag.provider.generate = first_only
    conversation, _, _ = ask(client, "approval production team budget")
    with sessions.begin() as db:
        message = db.scalar(select(Message))
        dependencies = list(
            db.scalars(select(Dependency).where(Dependency.message_id == message.id))
        )
        assert len(dependencies) >= 2
        uncited = next(d for d in dependencies if d.evidence_id == "E2")
        user = db.scalar(select(User).where(User.subject == "alice"))
        permission = db.scalar(
            select(MockPermission).where(
                MockPermission.document_id == uncited.document_id,
                MockPermission.user_id == user.id,
            )
        )
        permission.decision = "deny"
    assert client.get(f"/api/v1/conversations/{conversation}").json()["turns"][0][
        "unavailable"
    ]


def test_invalid_citation_rejected(instance):
    app, client, _ = instance
    login(client)

    async def invalid(*args):
        return Answer(
            status="answered",
            coverage="sufficient",
            answer_markdown="Invented [E999]",
            citations=[CitationRef(evidence_id="E999")],
        )

    app.state.rag.provider.generate = invalid
    _, _, events = ask(client)
    assert "INVALID_ANSWER" in events.text
    assert "Invented" not in events.text


def test_origin_csrf_auth_and_safe_validation(instance):
    _, client, _ = instance
    assert client.get("/api/v1/conversations").status_code == 401
    login(client)
    assert client.get("/api/v1/admin/audit").status_code == 403
    client.headers.pop("x-csrf-token")
    assert client.post("/api/v1/conversations", json={}).status_code == 403
    login(client)
    assert (
        client.post(
            "/api/v1/conversations", json={}, headers={"origin": "https://evil.example"}
        ).status_code
        == 403
    )
    rejected = client.post(
        "/api/v1/dev/login", json={"subject": "secret-value-not-to-echo"}
    )
    assert rejected.status_code == 422
    assert "secret-value-not-to-echo" not in rejected.text


def test_scope_revision_and_egress_changes_hide_history(instance):
    _, client, sessions = instance
    login(client)
    conversation, _, _ = ask(client)
    with sessions.begin() as db:
        connection = db.scalar(select(Connection))
        connection.egress_approved = False
    assert client.get(f"/api/v1/conversations/{conversation}").json()["turns"][0][
        "unavailable"
    ]


def test_source_timeout_fails_closed(instance):
    app, client, _ = instance
    login(client)

    async def timeout(*args):
        raise TimeoutError

    app.state.rag.connector.check_read_access = timeout
    _, _, events = ask(client)
    assert "finance approval" not in events.text


def test_production_refuses_mock_or_unimplemented_identity():
    with pytest.raises(ValidationError, match="Mock mode"):
        Settings(environment="production", mock_mode=True)
    with pytest.raises(ValidationError, match="Production serving is gated"):
        Settings(environment="production", mock_mode=False)


def test_secret_encryption_and_purpose_binding():
    vault = SecretVault(Fernet.generate_key().decode())
    ciphertext = vault.encrypt("test-secret", "provider:1")
    assert "test-secret" not in ciphertext
    assert vault.decrypt(ciphertext, "provider:1") == "test-secret"
    with pytest.raises(InvalidToken):
        vault.decrypt(ciphertext, "provider:2")


def test_delete_removes_lineage_and_requests(instance):
    _, client, sessions = instance
    login(client)
    conversation, _, _ = ask(client)
    assert client.delete(f"/api/v1/conversations/{conversation}").status_code == 200
    with sessions() as db:
        assert not db.scalar(select(Dependency))
        assert not db.scalar(select(ChatRequest))
