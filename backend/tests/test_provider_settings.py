from conftest import login
from cryptography.fernet import Fernet
from sqlalchemy import select


def test_provider_requires_admin_and_encryption(instance):
    app, client, _ = instance
    login(client)
    payload = {
        "provider": "openai",
        "name": "Primary",
        "model": "gpt-4.1-mini",
        "api_key": "secret-test-key",
    }
    assert client.post("/api/v1/workspace/providers", json=payload).status_code == 403
    login(client, "admin")
    assert client.post("/api/v1/workspace/providers", json=payload).status_code == 503


def test_keys_write_only_and_single_activation(instance):
    from app.db.models import Credential, Workspace

    app, client, sessions = instance
    key = Fernet.generate_key().decode()
    app.state.container.provider_settings.repository.key = key
    login(client, "admin")
    payload = {
        "provider": "openai",
        "name": "Primary",
        "model": "gpt-4.1-mini",
        "api_key": "secret-test-key",
    }
    one = client.post("/api/v1/workspace/providers", json=payload)
    assert one.status_code == 201
    two = client.post(
        "/api/v1/workspace/providers", json={**payload, "name": "Secondary"}
    )
    assert two.status_code == 201
    for config in (one.json(), two.json()):
        assert (
            client.post(
                f"/api/v1/workspace/providers/{config['id']}/activate"
            ).status_code
            == 200
        )
    views = client.get("/api/v1/workspace/providers").json()
    assert sum(v["active"] for v in views) == 1
    assert "secret-test-key" not in str(views)
    with sessions() as db:
        assert db.get(Workspace, "demo").active_provider_id == two.json()["id"]
        assert "secret-test-key" not in db.scalar(select(Credential)).ciphertext
    assert (
        client.delete(f"/api/v1/workspace/providers/{two.json()['id']}").status_code
        == 200
    )
    assert all(
        not v["active"] for v in client.get("/api/v1/workspace/providers").json()
    )


def test_foreign_provider_activation_denied(instance):
    app, client, sessions = instance
    app.state.container.provider_settings.repository.key = (
        Fernet.generate_key().decode()
    )
    login(client, "admin")
    assert (
        client.post("/api/v1/workspace/providers/not-owned/activate").status_code == 404
    )


def test_structured_generation_adapters_use_fixed_endpoints_and_validate_answers():
    import asyncio
    import json

    import httpx
    from app.adapters.generation import ExternalGenerationProvider
    from app.models.provider_settings import ProviderSnapshot
    from app.models.rag import Evidence

    expected = {
        "status": "answered",
        "coverage": "sufficient",
        "answer_markdown": "Approval is required [E1].",
        "citations": [{"evidence_id": "E1"}],
        "warnings": [],
    }
    evidence = [
        Evidence(
            evidence_id="E1",
            document_id="d",
            revision_id="r",
            chunk_id="c",
            grant_id="g",
            grant_generation=1,
            text="Approval is required.",
            title="Policy",
            locator="Section 1",
            source_url="",
        )
    ]
    seen = []

    def respond(request):
        seen.append(request)
        body = json.loads(request.content)
        if request.url.host == "api.openai.com":
            assert body["store"] is False
            assert body["text"]["format"]["strict"] is True
            return httpx.Response(
                200,
                json={
                    "status": "completed",
                    "output": [
                        {
                            "content": [
                                {"type": "output_text", "text": json.dumps(expected)}
                            ]
                        }
                    ],
                },
            )
        assert request.url.host == "api.anthropic.com"
        assert body["tool_choice"]["name"] == "answer"
        return httpx.Response(
            200,
            json={
                "stop_reason": "tool_use",
                "content": [{"type": "tool_use", "name": "answer", "input": expected}],
            },
        )

    for provider in ("openai", "anthropic"):
        snapshot = ProviderSnapshot(
            "p", "w", provider, "approved-model", 1, "private-key"
        )
        result = asyncio.run(
            ExternalGenerationProvider(snapshot, httpx.MockTransport(respond)).generate(
                "Approval?", evidence
            )
        )
        assert result.model_dump() == expected
        assert "private-key" not in repr(snapshot)
    assert len(seen) == 2


def test_provider_error_does_not_fall_back():
    import asyncio

    import httpx
    import pytest
    from app.adapters.generation import ExternalGenerationProvider
    from app.models.errors import ApplicationError
    from app.models.provider_settings import ProviderSnapshot

    calls = []

    def respond(request):
        calls.append(request.url.host)
        return httpx.Response(503, text="secret server failure")

    snapshot = ProviderSnapshot("p", "w", "openai", "approved", 1, "private-key")
    with pytest.raises(ApplicationError) as error:
        asyncio.run(
            ExternalGenerationProvider(snapshot, httpx.MockTransport(respond)).generate(
                "Question", []
            )
        )
    assert calls == ["api.openai.com"]
    assert "secret" not in error.value.message
