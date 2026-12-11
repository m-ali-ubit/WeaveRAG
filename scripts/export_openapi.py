"""Export the actual FastAPI schema without connecting to external services."""

import json
from pathlib import Path

from app.main import app

root = Path(__file__).resolve().parents[1]
(root / "docs" / "openapi.json").write_text(json.dumps(app.openapi(), indent=2) + "\n")
