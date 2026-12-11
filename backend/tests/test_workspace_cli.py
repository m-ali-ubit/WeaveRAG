import json
import os
import subprocess
from pathlib import Path

from app.db.models import Workspace


def test_operator_can_reissue_initial_admin_invitation(instance):
    _, _, sessions = instance
    with sessions.begin() as db:
        db.add(
            Workspace(
                id="recovery",
                name="Recovery",
                source="google_drive",
                organization="example.com",
            )
        )
    root = Path(__file__).parents[2]
    result = subprocess.run(
        [
            str(root / ".venv/bin/python"),
            "-m",
            "app.cli",
            "invite-admin",
            "--workspace",
            "recovery",
            "--admin-email",
            "admin@example.com",
        ],
        cwd=root,
        capture_output=True,
        text=True,
        env={**os.environ, "WEAVERAG_DATABASE_URL": str(sessions.kw["bind"].url)},
    )
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["workspace_id"] == "recovery"
    assert "invite=" in data["admin_invitation"]
