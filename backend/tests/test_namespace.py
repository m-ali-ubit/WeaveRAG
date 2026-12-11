from app.ingestion import activate_fixture
from app.persistence import Connection, Edge, Grant, MockPermission, User
from conftest import login
from sqlalchemy import select
from test_security import ask


def test_identical_external_ids_do_not_merge_permissions(instance):
    _, client, sessions = instance
    login(client, "bob")
    with sessions.begin() as db:
        bob = db.scalar(select(User).where(User.subject == "bob"))
        connection = Connection(
            connector="demo", name="Second workspace", namespace="second-v1"
        )
        db.add(connection)
        db.flush()
        grant = Grant(user_id=bob.id, connection_id=connection.id)
        db.add(grant)
        db.flush()
        from app.db.models import Workspace

        db.get(Workspace, bob.workspace_id).active_connection_id = connection.id
        # Same external ID as Alice's private document, but a different source identity.
        doc = activate_fixture(
            db,
            connection,
            "budget",
            "Public demo budget",
            "The expansion budget is $10.",
        )
        db.add(Edge(grant_id=grant.id, document_id=doc.id))
        db.add(MockPermission(user_id=bob.id, document_id=doc.id))
    _, _, events = ask(client, "What is the expansion budget?")
    assert "$10" in events.text
    assert "$250,000" not in events.text
    assert "Confidential budget plan" not in events.text
