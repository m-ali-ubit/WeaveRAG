"""Resource-bounded parser process. It receives file paths, never API credentials."""

import resource
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree


def parse(path: str, mime: str) -> str:
    if mime == "application/pdf":
        from pypdf import PdfReader

        reader = PdfReader(path, strict=True)
        if reader.is_encrypted or len(reader.pages) > 500:
            raise ValueError("Unsupported PDF")
        pieces, total = [], 0
        for page in reader.pages:
            text = page.extract_text() or ""
            total += len(text.encode())
            if total > 1024 * 1024:
                raise ValueError("Text too large")
            pieces.append(text)
        return "\n".join(pieces)
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        if len(entries) > 1000 or sum(e.file_size for e in entries) > 32 * 1024 * 1024:
            raise ValueError("Archive too large")
        document = archive.read("word/document.xml")
        if b"<!DOCTYPE" in document.upper() or b"<!ENTITY" in document.upper():
            raise ValueError("XML declarations forbidden")
        root = ElementTree.fromstring(document)
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        text = "\n".join("".join(p.itertext()) for p in root.findall(".//w:p", ns))
        if len(text.encode()) > 1024 * 1024:
            raise ValueError("Text too large")
        return text


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024 + 1024, 1024 * 1024 + 1024))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    Path(sys.argv[2]).write_text(parse(sys.argv[1], sys.argv[3]), encoding="utf-8")
