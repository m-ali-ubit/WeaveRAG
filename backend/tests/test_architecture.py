"""Enforce the approved dependency boundary, not a particular function layout."""

import ast
from pathlib import Path

APP = Path(__file__).parents[1] / "app"


def test_operations_do_not_depend_on_frameworks_or_persistence():
    assert (
        APP / "operations"
    ).is_dir(), "Business operations must have a persistence-free boundary"
    violations = []
    for layer in ("operations", "ports", "models"):
        for path in (APP / layer).rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text())):
                imports = (
                    [node.module or ""]
                    if isinstance(node, ast.ImportFrom)
                    else (
                        [alias.name for alias in node.names]
                        if isinstance(node, ast.Import)
                        else []
                    )
                )
                for name in imports:
                    if name.split(".")[0] in {
                        "fastapi",
                        "sqlalchemy",
                        "celery",
                    } or name.startswith(
                        ("app.db", "app.persistence", "app.composition")
                    ):
                        violations.append(f"{path.relative_to(APP)} imports {name}")
    assert not violations, violations


def test_routers_do_not_execute_sql_or_import_orm():
    assert (APP / "routers").is_dir(), "HTTP routing must be separated from persistence"
    for path in (APP / "routers").rglob("*.py"):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                assert not (node.module or "").startswith(
                    ("sqlalchemy", "app.db", "app.persistence")
                )


def test_migrations_and_compatibility_use_one_metadata():
    from app.db.models import Base
    from app.persistence import Base as CompatibilityBase

    assert Base is CompatibilityBase
