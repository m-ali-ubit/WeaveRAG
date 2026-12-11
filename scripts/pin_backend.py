"""Pin tested installed versions and produce a reproducible dependency snapshot."""

import importlib.metadata
import re
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
path = root / "backend" / "pyproject.toml"
text = path.read_text()


def pin(match):
    package = match[1]
    base = package.split("[")[0]
    return f'"{package}=={importlib.metadata.version(base)}"'


path.write_text(re.sub(r'"([a-zA-Z0-9_-]+(?:\[[a-zA-Z0-9_,]+\])?)==[^"\s]+"', pin, text))
output = subprocess.check_output([str(root / ".venv/bin/pip"), "freeze"], text=True)
lines = [line for line in output.splitlines() if not line.startswith(("-e ", "#", "weaverag"))]
(root / "backend" / "requirements.lock").write_text("\n".join(lines) + "\n")
