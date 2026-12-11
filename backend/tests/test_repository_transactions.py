import pytest
from app.models.rag import Answer, Evidence
from app.persistence import ChatRequest, Conversation, Dependency, Message, User
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError


def running_request(sessions):
    with sessions.begin() as db:
        user = db.scalar(select(User).where(User.subject == "alice"))
        conversation = Conversation(owner_id=user.id, title="Test", created_at=0)
        db.add(conversation)
        db.flush()
        request = ChatRequest(
            owner_id=user.id,
            conversation_id=conversation.id,
            client_request_id="k",
            body_hash="h",
            question="q",
            created_at=0,
            state="running",
        )
        db.add(request)
        db.flush()
        return request.id


def test_cancelled_request_cannot_persist_answer(instance):
    from app.db.rag import SqlRagRepository

    _, _, sessions = instance
    request_id = running_request(sessions)
    with sessions.begin() as db:
        db.get(ChatRequest, request_id).state = "cancelled"
    answer = Answer(
        status="insufficient_evidence", coverage="none", answer_markdown="No evidence"
    )
    assert not SqlRagRepository(sessions).persist_answer_with_lineage(
        request_id, answer, []
    )
    with sessions() as db:
        assert not db.scalar(select(Message))


def test_lineage_failure_rolls_back_message_and_request_state(instance):
    from app.db.rag import SqlRagRepository

    _, _, sessions = instance
    request_id = running_request(sessions)
    answer = Answer(
        status="insufficient_evidence", coverage="none", answer_markdown="No evidence"
    )
    from app.persistence import Chunk, Document, Grant

    with sessions() as db:
        doc = db.scalar(select(Document).where(Document.external_id == "purchasing"))
        chunk = db.scalar(select(Chunk).where(Chunk.revision_id == doc.active_revision))
        user = db.scalar(select(User).where(User.subject == "alice"))
        grant = db.scalar(select(Grant).where(Grant.user_id == user.id))
        valid = Evidence(
            evidence_id="E1",
            document_id=doc.id,
            revision_id=doc.active_revision,
            chunk_id=chunk.id,
            grant_id=grant.id,
            grant_generation=grant.generation,
            text=chunk.text,
            title=doc.title,
            locator=chunk.locator,
            source_url="",
        )
    invalid = valid.model_copy(update={"evidence_id": "E2", "chunk_id": "missing"})
    with pytest.raises(IntegrityError):
        SqlRagRepository(sessions).persist_answer_with_lineage(
            request_id, answer, [valid, invalid]
        )
    with sessions() as db:
        assert db.get(ChatRequest, request_id).state == "running"
        assert not db.scalar(select(Message))
        assert not db.scalar(select(Dependency))


def test_enqueue_failure_rolls_back_job_outbox_and_audit(instance):
    from app.db.grants import SqlGrantRepository
    from app.persistence import Audit, Grant, Outbox, SyncJob
    from sqlalchemy import event

    _, _, sessions = instance
    with sessions() as db:
        owner = db.scalar(select(User).where(User.subject == "alice"))
        grant = db.scalar(select(Grant).where(Grant.user_id == owner.id))
        owner_id, grant_id = owner.id, grant.id

    def reject_outbox(db, context, instances):
        if any(isinstance(row, Outbox) for row in db.new):
            raise RuntimeError("simulated outbox persistence failure")

    event.listen(sessions.class_, "before_flush", reject_outbox)
    try:
        with pytest.raises(RuntimeError, match="outbox persistence"):
            SqlGrantRepository(sessions).enqueue_sync_with_outbox(owner_id, grant_id)
    finally:
        event.remove(sessions.class_, "before_flush", reject_outbox)
    with sessions() as db:
        assert not db.scalar(select(SyncJob))
        assert not db.scalar(select(Outbox))
        assert not db.scalar(select(Audit).where(Audit.action == "sync.enqueue"))


def test_conversation_delete_failure_rolls_back_all_related_rows(instance):
    from app.db.conversations import SqlConversationRepository
    from conftest import login
    from sqlalchemy import event
    from test_security import ask

    _, client, sessions = instance
    login(client)
    conversation_id, _, _ = ask(client)
    with sessions() as db:
        owner_id = db.get(Conversation, conversation_id).owner_id
        message_id = db.scalar(select(Message.id))
        request_id = db.scalar(select(ChatRequest.id))
        dependency_id = db.scalar(select(Dependency.id))

    def reject_delete(db, context, instances):
        if any(isinstance(row, Conversation) for row in db.deleted):
            raise RuntimeError("simulated delete persistence failure")

    event.listen(sessions.class_, "before_flush", reject_delete)
    try:
        with pytest.raises(RuntimeError, match="delete persistence"):
            SqlConversationRepository(sessions).delete_owned(owner_id, conversation_id)
    finally:
        event.remove(sessions.class_, "before_flush", reject_delete)
    with sessions() as db:
        assert db.get(Conversation, conversation_id)
        assert db.get(Message, message_id)
        assert db.get(ChatRequest, request_id)
        assert db.get(Dependency, dependency_id)
