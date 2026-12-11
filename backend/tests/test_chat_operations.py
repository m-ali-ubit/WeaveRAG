import asyncio

from app.models.records import RequestSnapshot
from app.operations.chat import ChatOperations


class Requests:
    state = "running"
    result = None

    async def claim_pending_request(self, request_id):
        return RequestSnapshot(request_id, "u", "c", "question", (), "running", None)

    async def candidate_identifiers(self, user_id, sources, limit):
        return []

    async def request_snapshot(self, request_id):
        return RequestSnapshot(request_id, "u", "c", "question", (), self.state, None)

    async def persist_answer_with_lineage(self, request_id, answer, evidence):
        self.result = (answer, evidence)
        return True

    async def fail_running_request(self, request_id, code):
        raise AssertionError(code)


def test_empty_retrieval_is_handled_without_database_or_provider():
    store = Requests()
    operations = ChatOperations(store, None, None)
    asyncio.run(operations.process("r"))
    answer, evidence = store.result
    assert answer.status == "insufficient_evidence"
    assert answer.coverage == "none"
    assert answer.citations == []
    assert evidence == []


def test_cancelled_request_does_not_persist_generated_message():
    store = Requests()
    store.state = "cancelled"
    asyncio.run(ChatOperations(store, None, None).process("r"))
    assert store.result is None


def test_cancellation_during_generation_prevents_atomic_completion(instance):
    from uuid import uuid4

    from app.persistence import ChatRequest, Dependency, Message
    from asyncer import asyncify
    from conftest import login
    from sqlalchemy import select

    app, client, sessions = instance
    login(client)
    conversation_id = client.post("/api/v1/conversations", json={}).json()["id"]
    queued = client.post(
        f"/api/v1/conversations/{conversation_id}/requests",
        json={"question": "purchasing approval", "client_request_id": str(uuid4())},
    ).json()

    async def exercise():
        entered, release = asyncio.Event(), asyncio.Event()
        original = app.state.rag.provider.generate

        async def paused(question, evidence):
            entered.set()
            await release.wait()
            return await original(question, evidence)

        app.state.rag.provider.generate = paused
        processing = asyncio.create_task(app.state.rag.process(queued["request_id"]))
        await asyncio.wait_for(entered.wait(), 2)
        response = await asyncify(client.post)(
            f"/api/v1/chat-requests/{queued['request_id']}/cancel"
        )
        assert response.status_code == 200
        release.set()
        await asyncio.wait_for(processing, 2)

    asyncio.run(exercise())
    with sessions() as db:
        assert db.get(ChatRequest, queued["request_id"]).state == "cancelled"
        assert not db.scalar(select(Message))
        assert not db.scalar(select(Dependency))
