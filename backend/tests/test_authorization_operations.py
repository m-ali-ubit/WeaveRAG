import asyncio

import pytest
from app.models.rag import AccessVerdict, Decision, SourceRef
from app.models.records import AuthorizationSnapshot, Candidate
from app.persistence import Connection, Document, Grant, Revision, User
from sqlalchemy import select


def test_local_state_is_checked_again_after_source_verdict():
    from app.operations.authorization import AuthorizationOperations

    class Store:
        valid = True

        async def authorization_snapshot(self, user_id, candidate):
            return AuthorizationSnapshot(
                SourceRef(connection_id="c", namespace="n", external_id="d"), self.valid
            )

    store = Store()

    class Source:
        async def check_read_access(self, user_id, ref):
            store.valid = False
            return AccessVerdict(decision=Decision.ALLOW, reason="test")

    operations = AuthorizationOperations(store, Source())
    assert not asyncio.run(operations.authorized("u", Candidate("d", "r", "g", 1)))


@pytest.mark.parametrize(
    "mutation",
    [
        "principal_activity",
        "grant_activity",
        "grant_owner",
        "grant_connection",
        "grant_generation",
        "grant_selection",
        "document_connection",
        "document_tombstone",
        "document_egress",
        "document_scope",
        "document_revision",
        "connection_activity",
        "connection_egress",
        "connection_scope",
        "revision_state",
        "revision_document",
        "namespace",
        "external_id",
    ],
)
def test_real_local_predicate_detects_changes_during_source_check(instance, mutation):
    app, _, sessions = instance
    with sessions() as db:
        user = db.scalar(select(User).where(User.subject == "alice"))
        doc = db.scalar(select(Document).where(Document.external_id == "purchasing"))
        other = db.scalar(select(Document).where(Document.external_id == "handbook"))
        grant = db.scalar(select(Grant).where(Grant.user_id == user.id))
        user_id, document_id, other_id, connection_id = (
            user.id,
            doc.id,
            other.id,
            doc.connection_id,
        )
        candidate = Candidate(doc.id, doc.active_revision, grant.id, grant.generation)
        other_revision = other.active_revision

    async def mutate_during_read(reader, ref):
        with sessions.begin() as db:
            if mutation == "principal_activity":
                db.get(User, user_id).active = False
            elif mutation == "grant_owner":
                owner = User(subject="new-reader", name="Reader", role="user")
                db.add(owner)
                db.flush()
                db.get(Grant, candidate.grant_id).user_id = owner.id
            elif mutation in {"grant_connection", "document_connection"}:
                connection = Connection(
                    connector="demo", name="Other source", namespace="other"
                )
                db.add(connection)
                db.flush()
                target = (
                    db.get(Grant, candidate.grant_id)
                    if mutation == "grant_connection"
                    else db.get(Document, document_id)
                )
                target.connection_id = connection.id
            elif mutation == "grant_generation":
                db.get(Grant, candidate.grant_id).generation += 1
            elif mutation == "grant_activity":
                db.get(Grant, candidate.grant_id).active = False
            elif mutation == "grant_selection":
                db.get(Grant, candidate.grant_id).selected = False
            elif mutation == "document_tombstone":
                db.get(Document, document_id).tombstoned = True
            elif mutation == "document_egress":
                db.get(Document, document_id).egress_approved = False
            elif mutation == "document_scope":
                db.get(Document, document_id).scope_generation += 1
            elif mutation == "document_revision":
                db.get(Document, document_id).active_revision = other_revision
            elif mutation == "connection_activity":
                db.get(Connection, connection_id).active = False
            elif mutation == "connection_egress":
                db.get(Connection, connection_id).egress_approved = False
            elif mutation == "connection_scope":
                db.get(Connection, connection_id).scope_generation += 1
            elif mutation == "revision_state":
                db.get(Revision, candidate.revision_id).state = "superseded"
            elif mutation == "revision_document":
                db.get(Revision, candidate.revision_id).document_id = other_id
            elif mutation == "namespace":
                db.get(Document, document_id).namespace = "changed-source-identity"
            else:
                db.get(Document, document_id).external_id = "changed-source-identifier"
        return AccessVerdict(decision=Decision.ALLOW, reason="test")

    app.state.rag.connector.check_read_access = mutate_during_read
    assert not asyncio.run(app.state.rag.authorization.authorized(user_id, candidate))
