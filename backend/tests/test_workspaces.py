from app.db.models import Connection, Grant, User, Workspace
from conftest import login
from sqlalchemy import select


def test_workspace_metadata_and_scoped_session(instance):
    _, client, _ = instance
    session = login(client, "admin")
    assert session["workspace"]["id"]
    assert session["workspace"]["source"] == "demo"
    assert client.get("/api/v1/workspace").status_code == 200


def test_cross_workspace_grant_is_not_retrievable(instance):
    _, client, sessions = instance
    login(client, "alice")
    with sessions.begin() as db:
        alice = db.scalar(select(User).where(User.subject == "alice"))
        db.add(Workspace(id="foreign", name="Other", source="demo"))
        db.flush()
        foreign = Connection(
            workspace_id="foreign", connector="demo", name="Other", namespace="other"
        )
        db.add(foreign)
        db.flush()
        db.add(Grant(user_id=alice.id, connection_id=foreign.id))
    rows = client.get("/api/v1/source-grants").json()
    assert all(row["name"] != "Other" for row in rows)


def test_notion_removed_from_catalog(instance):
    _, client, _ = instance
    login(client)
    assert "notion" not in [
        s["id"] for s in client.get("/api/v1/catalog/sources").json()
    ]


def test_removed_admin_cannot_complete_a_previously_authenticated_write(instance):
    import pytest
    from app.models.errors import ApplicationError
    from app.models.provider_settings import ProviderInput

    _, client, sessions = instance
    login(client, "admin")
    container = client.app.state.container
    stale = container.identity.authenticate(
        client.cookies["weaverag_session"], "", False
    )
    with sessions.begin() as db:
        db.get(User, stale.id).active = False
    attempts = [
        lambda: container.workspaces.invite(stale, "attacker@example.com", "admin"),
        lambda: container.provider_settings.create(
            stale,
            ProviderInput(
                provider="openai",
                name="Unauthorized",
                model="gpt-4.1-mini",
                api_key="private-key",
            ),
        ),
        lambda: container.connections.disconnect(stale),
    ]
    for attempt in attempts:
        with pytest.raises(ApplicationError) as error:
            attempt()
        assert error.value.status == 403
