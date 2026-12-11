from app.composition import create_container
from app.main import create_app
from app.models.rag import Answer, CitationRef
from conftest import login
from fastapi.testclient import TestClient
from test_security import ask


def test_container_injects_provider_without_replacing_application_internals(instance):
    _, _, sessions = instance

    class Provider:
        async def generate(self, question, evidence):
            return Answer(
                status="answered",
                coverage="partial",
                answer_markdown="Injected [E1]",
                citations=[CitationRef(evidence_id="E1")],
            )

    from app.config import Settings

    container = create_container(
        Settings(environment="test"), sessions=sessions, provider=Provider()
    )
    with TestClient(create_app(container=container)) as client:
        login(client)
        _, _, events = ask(client)
        assert "event: completed" in events.text
        assert "Injected [E1]" in events.text


def test_worker_entrypoint_preserves_task_names():
    from app.jobs import celery

    assert "weaverag.sync" in celery.tasks
    assert "weaverag.dispatch" in celery.tasks
