import os
import subprocess
from pathlib import Path

from sqlalchemy import create_engine, text


def test_demo_migration_preserves_history(tmp_path):
    root = Path(__file__).parents[2]
    url = f"sqlite:///{tmp_path}/migration.db"
    env = {**os.environ, "WEAVERAG_DATABASE_URL": url}
    command = [str(root / ".venv/bin/alembic"), "-c", "backend/alembic.ini", "upgrade"]
    subprocess.run(
        command + ["b3f2a0ec9ca5"], cwd=root, env=env, check=True, capture_output=True
    )
    engine = create_engine(url)
    with engine.begin() as db:
        db.execute(text("INSERT INTO users VALUES ('u','alice','Alice','admin',1)"))
        db.execute(
            text(
                "INSERT INTO source_connections VALUES ('c','demo','Demo','synthetic-v1',1,1,1)"
            )
        )
        db.execute(
            text("INSERT INTO conversations VALUES ('conversation','u','Preserved',1)")
        )
        db.execute(text("INSERT INTO sessions VALUES ('token','u','csrf',9999999999)"))
    result = subprocess.run(
        command + ["head"], cwd=root, env=env, capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    with engine.connect() as db:
        assert (
            db.execute(text("SELECT workspace_id FROM users WHERE id='u'")).scalar()
            == "demo"
        )
        assert (
            db.execute(text("SELECT title FROM conversations")).scalar() == "Preserved"
        )
        assert (
            db.execute(
                text("SELECT active_connection_id FROM workspaces WHERE id='demo'")
            ).scalar()
            == "c"
        )
        assert not db.execute(text("PRAGMA foreign_key_check")).all()
    engine.dispose()
