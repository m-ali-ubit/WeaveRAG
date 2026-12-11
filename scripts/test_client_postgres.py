"""Check migrations and concurrency in an empty disposable weaverag_test_* PostgreSQL database.

Run with WEAVERAG_TEST_DATABASE_URL set explicitly; this script creates test records.
"""

import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

from app.db.connections import SqlConnectionRepository
from app.db.database import database
from app.db.identity import principal
from app.db.models import Invitation, User, Workspace
from app.db.provider_settings import SqlProviderSettingsRepository
from app.models.connections import SwitchInput
from app.models.errors import ApplicationError
from app.models.provider_settings import ProviderInput
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import make_url

url = os.environ.get("WEAVERAG_TEST_DATABASE_URL", "")
if not url or not (make_url(url).database or "").startswith("weaverag_test_"):
    raise SystemExit(
        "Set WEAVERAG_TEST_DATABASE_URL to an empty PostgreSQL database named weaverag_test_*"
    )
check_env = {
    **os.environ,
    "WEAVERAG_DATABASE_URL": url,
    "WEAVERAG_ENVIRONMENT": "test",
    "WEAVERAG_MOCK_MODE": "true",
}
for _ in range(100):
    try:
        engine = create_engine(url)
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        engine.dispose()
        break
    except Exception:
        time.sleep(0.2)
else:
    raise SystemExit("PostgreSQL did not become ready")
if inspect(create_engine(url)).get_table_names():
    raise SystemExit("The integration test requires an empty disposable database")
command = [".venv/bin/alembic", "-c", "backend/alembic.ini", "upgrade"]
subprocess.run(command + ["b3f2a0ec9ca5"], check=True, env=check_env)
engine, sessions = database(url)
with engine.begin() as db:
    db.execute(text("INSERT INTO users VALUES ('u','pg-admin','Admin','admin',true)"))
    db.execute(
        text(
            "INSERT INTO source_connections VALUES ('c','demo','Demo','synthetic-v1',true,1,true)"
        )
    )
    db.execute(
        text("INSERT INTO conversations VALUES ('conversation','u','Preserved',1)")
    )
subprocess.run(command + ["head"], check=True, env=check_env)
with sessions() as db:
    actor = principal(db.get(User, "u"), db.get(Workspace, "demo"))
    assert db.get(Workspace, "demo").active_connection_id == "c"
    assert db.execute(text("SELECT title FROM conversations")).scalar() == "Preserved"
store = SqlProviderSettingsRepository(sessions, Fernet.generate_key().decode())
configs = [
    store.create(
        actor,
        ProviderInput(
            provider="openai",
            name=f"Provider {i}",
            model="gpt-4.1-mini",
            api_key="test-only-key",
        ),
    )
    for i in range(2)
]
with ThreadPoolExecutor(max_workers=2) as workers:
    list(workers.map(lambda config: store.activate(actor, config.id), configs))
assert sum(config.active for config in store.list("demo")) == 1
connections = SqlConnectionRepository(sessions, "")


def reject(mapper, connection, target):
    raise RuntimeError("Persistence failure")


event.listen(Invitation, "before_insert", reject)
try:
    try:
        connections.switch(
            actor,
            SwitchInput(
                source="google_drive",
                organization="example.com",
                admin_email="admin@example.com",
            ),
            "test-hash",
            time.time() + 3600,
        )
        raise AssertionError("Expected rollback")
    except RuntimeError:
        pass
finally:
    event.remove(Invitation, "before_insert", reject)
with sessions() as db:
    assert db.get(Workspace, "demo").source == "demo"
with sessions.begin() as db:
    db.get(User, "u").active = False
try:
    store.activate(actor, configs[0].id)
    raise AssertionError("Removed admin wrote configuration")
except ApplicationError as error:
    assert error.status == 403
engine.dispose()
print(
    "PostgreSQL passed: populated migration, concurrent single-provider activation, atomic switch rollback, stale-admin rejection."
)
