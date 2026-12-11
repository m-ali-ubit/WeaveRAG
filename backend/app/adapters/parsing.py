import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from app.adapters.source_http import MAX_DOCUMENT_BYTES, text_content
from app.models.errors import ApplicationError

PDF = "application/pdf"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
SUPPORTED_BINARY = {PDF, DOCX}


def parse_document(raw: bytes, mime: str) -> str:
    if len(raw) > MAX_DOCUMENT_BYTES:
        raise ApplicationError(422, "Document exceeds the supported size")
    if mime not in SUPPORTED_BINARY:
        return text_content(raw)
    with TemporaryDirectory(prefix="weaverag-parse-") as directory:
        path = Path(directory) / "document"
        output = Path(directory) / "text"
        path.write_bytes(raw)
        try:
            result = subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).with_name("parse_worker.py")),
                    str(path),
                    str(output),
                    mime,
                ],
                timeout=12,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
                check=False,
            )
            if (
                result.returncode
                or not output.exists()
                or output.stat().st_size > 1024 * 1024
            ):
                raise ValueError("Parser failed")
            text = output.read_text()
            if not text.strip():
                raise ValueError("No extractable text")
            return text
        except (subprocess.TimeoutExpired, OSError, ValueError):
            raise ApplicationError(
                422, "Document could not be parsed within the supported limits"
            ) from None
