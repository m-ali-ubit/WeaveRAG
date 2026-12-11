import time

import pytest
from app.models.errors import ApplicationError
from conftest import login
from sqlalchemy import select


def test_invite_requires_admin_and_is_write_only(instance):
    _, client, _ = instance
    login(client)
    assert (
        client.post(
            "/api/v1/workspace/invitations", json={"email": "new@example.com"}
        ).status_code
        == 403
    )
    login(client, "admin")
    result = client.post(
        "/api/v1/workspace/invitations", json={"email": "new@example.com"}
    )
    assert result.status_code == 201
    assert result.json()["link"]
    assert "link" not in client.get("/api/v1/workspace/invitations").json()[0]


def test_invitation_mismatch_expiry_and_replay(instance):
    from app.db.models import Invitation
    from app.db.workspaces import SqlWorkspaceRepository
    from app.models.workspaces import VerifiedIdentity
    from app.operations.workspaces import WorkspaceOperations

    _, client, sessions = instance
    login(client, "admin")
    principal = client.app.state.container.identity.authenticate(
        client.cookies["weaverag_session"], "", False
    )
    service = WorkspaceOperations(
        SqlWorkspaceRepository(sessions), "http://localhost:5173"
    )
    link = service.invite(principal, "new@example.com", "user")
    token = link.link.split("invite=")[1].split("&")[0]
    identity = VerifiedIdentity(
        issuer="demo",
        subject="new",
        email="other@example.com",
        name="New",
        organization="",
        source="demo",
    )
    with pytest.raises(ApplicationError):
        service.accept(token, identity)
    identity = identity.model_copy(update={"email": "new@example.com"})
    member = service.accept(token, identity)
    assert member.workspace_id == principal.workspace_id
    with pytest.raises(ApplicationError):
        service.accept(token, identity)
    expired = service.invite(principal, "old@example.com", "user")
    with sessions.begin() as db:
        db.scalar(
            select(Invitation).where(Invitation.email == "old@example.com")
        ).expires_at = (time.time() - 1)
    with pytest.raises(ApplicationError):
        service.accept(expired.link.split("invite=")[1].split("&")[0], identity)


def test_last_admin_and_removed_session(instance):
    _, client, sessions = instance
    session = login(client, "admin")
    admin_id = session["user"]["id"]
    assert client.delete(f"/api/v1/workspace/members/{admin_id}").status_code == 409
    members = client.get("/api/v1/workspace/members").json()
    bob = next(m for m in members if m["name"] == "Bob Chen")
    assert client.delete(f"/api/v1/workspace/members/{bob['id']}").status_code == 200
    assert client.post("/api/v1/dev/login", json={"subject": "bob"}).status_code == 401
