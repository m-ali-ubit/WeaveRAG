import time
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

from app.models.connections import SourceDocument
from app.models.errors import ApplicationError
from app.models.workspaces import VerifiedIdentity
from cryptography.fernet import Fernet


class FakeOAuth:
    identity = None

    def exchange(self, registration, code, verifier, nonce, workspace):
        return self.identity, {
            "access_token": self.identity.subject,
            "refresh_token": "refresh",
            "expires_at": time.time() + 3600,
        }


class FakeDocuments:
    def validate_roots(self, token, roots):
        assert token == "admin-source" and roots == ["root"]

    def discover(self, token, roots):
        assert token == "admin-source"
        return [
            SourceDocument(
                external_id="public",
                title="Handbook",
                text="Purchases need approval.",
                source_url="",
            ),
            SourceDocument(
                external_id="private",
                title="Private budget",
                text="The secret budget is $99000.",
                source_url="",
            ),
        ], 0

    def read(self, token, external_id, roots):
        if external_id == "private" and token != "admin-source":
            raise ApplicationError(403, "Denied")
        return SourceDocument(
            external_id=external_id, title="Allowed", text="Allowed", source_url=""
        )


def sign_in(client, oauth, workspace, identity, invite=None, admin=False):
    oauth.identity = identity
    if admin:
        response = client.post("/api/v1/workspace/source/authorize")
    else:
        response = client.get(
            "/api/v1/oauth/start",
            params={"workspace": workspace, **({"invite": invite} if invite else {})},
        )
    assert response.status_code == 200, response.text
    state = parse_qs(urlparse(response.json()["url"]).query)["state"][0]
    response = client.get(
        "/api/v1/oauth/callback",
        params={"state": state, "code": "test-code"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "signin_error" not in response.headers["location"]
    session = client.get("/api/v1/session")
    assert session.status_code == 200, session.text
    client.headers["x-csrf-token"] = session.json()["csrf_token"]
    return session.json()


def test_admin_onboarding_invited_member_and_restricted_query(instance):
    app, client, sessions = instance
    container = app.state.container
    settings = container.settings
    settings.encryption_key = Fernet.generate_key().decode()
    settings.google_client_id, settings.google_client_secret = (
        "registered-client",
        "registered-secret",
    )
    container.provider_settings.repository.key = settings.encryption_key
    container.connections.tokens.repository.key = settings.encryption_key
    workspace = container.workspaces.repository.provision(
        "Client", "google_drive", "example.com"
    )
    initial = container.workspaces.create_invitation(
        workspace, "admin@example.com", "admin"
    )
    oauth = FakeOAuth()
    container.oauth.client = oauth
    admin = VerifiedIdentity(
        issuer="https://accounts.google.com",
        subject="admin-source",
        email="admin@example.com",
        name="Client admin",
        source="google_drive",
        organization="example.com",
    )
    token = parse_qs(urlparse(initial.link).query)["invite"][0]
    sign_in(client, oauth, workspace, admin, token)
    sign_in(client, oauth, workspace, admin, admin=True)
    docs = FakeDocuments()
    container.connections.sources["google_drive"] = docs
    container.rag.connector.sources["google_drive"] = docs
    assert (
        client.put("/api/v1/workspace/source", json={"roots": ["root"]}).status_code
        == 200
    )
    docs = FakeDocuments()
    container.connections.sources["google_drive"] = docs
    container.rag.connector.sources["google_drive"] = docs
    sync = client.post("/api/v1/workspace/source/sync")
    assert sync.status_code == 200, sync.text
    assert sync.json()["indexed"] == 2
    config = client.post(
        "/api/v1/workspace/providers",
        json={
            "provider": "openai",
            "name": "Primary",
            "model": "gpt-4.1-mini",
            "api_key": "test-provider-key",
        },
    ).json()
    assert (
        client.post(f"/api/v1/workspace/providers/{config['id']}/activate").status_code
        == 200
    )
    invited = client.post(
        "/api/v1/workspace/invitations", json={"email": "member@example.com"}
    ).json()
    member = VerifiedIdentity(
        issuer="https://accounts.google.com",
        subject="member-source",
        email="member@example.com",
        name="Member",
        source="google_drive",
        organization="example.com",
    )
    token = parse_qs(urlparse(invited["link"]).query)["invite"][0]
    sign_in(client, oauth, workspace, member, token)
    assert client.get("/api/v1/workspace/members").status_code == 403
    assert client.post("/api/v1/workspace/source/sync").status_code == 403
    conversation = client.post("/api/v1/conversations", json={}).json()["id"]
    request = client.post(
        f"/api/v1/conversations/{conversation}/requests",
        json={
            "question": "What is the secret budget?",
            "client_request_id": str(uuid4()),
        },
    )
    assert request.status_code == 202, request.text
    events = client.get(request.json()["events_path"]).text
    assert "$99000" not in events and "Private budget" not in events
    assert "insufficient_evidence" in events
