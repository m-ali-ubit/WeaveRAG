import pytest
from app.config import Settings
from app.main import create_app
from app.persistence import Base, database
from fastapi.testclient import TestClient


@pytest.fixture
def instance(tmp_path):
    engine, sessions = database(f"sqlite:///{tmp_path}/test.db")
    Base.metadata.create_all(engine)
    app = create_app(Settings(environment="test"), sessions=sessions)
    with TestClient(app) as client:
        yield app, client, sessions
    engine.dispose()


def login(client, subject="alice"):
    response = client.post("/api/v1/dev/login", json={"subject": subject})
    assert response.status_code == 200, response.text
    client.headers["x-csrf-token"] = response.json()["csrf_token"]
    return response.json()
