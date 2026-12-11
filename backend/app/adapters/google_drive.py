import re
from urllib.parse import quote

import httpx

from app.adapters.parsing import SUPPORTED_BINARY, parse_document
from app.adapters.source_http import SourceHTTP
from app.models.connections import SourceDocument
from app.models.errors import ApplicationError

BASE = "https://www.googleapis.com/drive/v3/files"


class GoogleDriveSource:
    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        self.http = SourceHTTP(transport)

    def metadata(self, token: str, file_id: str) -> dict:
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,200}", file_id):
            raise ApplicationError(422, "Invalid Google Drive identifier")
        return self.http.get(
            BASE + "/" + quote(file_id, safe=""),
            token,
            {
                "fields": "id,name,mimeType,parents,trashed,webViewLink",
                "supportsAllDrives": "true",
            },
        )

    def inside(
        self, token: str, file_id: str, roots: list[str], metadata: dict
    ) -> bool:
        pending, visited = [file_id], set()
        for _ in range(50):
            if not pending:
                return False
            current = pending.pop()
            if current in roots:
                return True
            if current in visited:
                continue
            visited.add(current)
            row = metadata if current == file_id else self.metadata(token, current)
            if row.get("trashed"):
                return False
            pending.extend(row.get("parents", []))
        raise ApplicationError(503, "Source ancestry could not be verified")

    def read(self, token: str, external_id: str, roots: list[str]) -> SourceDocument:
        metadata = self.metadata(token, external_id)
        if metadata.get("trashed") or not self.inside(
            token, external_id, roots, metadata
        ):
            raise ApplicationError(
                403, "Document is outside the configured source roots"
            )
        mime = metadata.get("mimeType", "")
        if mime == "application/vnd.google-apps.document":
            raw = self.http.get(
                BASE + "/" + quote(external_id) + "/export",
                token,
                {"mimeType": "text/plain"},
                content=True,
            )
        elif (
            mime.startswith("text/")
            or mime in {"application/json", "application/xml"} | SUPPORTED_BINARY
        ):
            raw = self.http.get(
                BASE + "/" + quote(external_id),
                token,
                {"alt": "media", "supportsAllDrives": "true"},
                content=True,
            )
        else:
            raise ApplicationError(422, "This document format is not supported yet")
        return SourceDocument(
            external_id=external_id,
            title=metadata.get("name", external_id),
            text=parse_document(
                raw,
                (
                    "text/plain"
                    if mime == "application/vnd.google-apps.document"
                    else mime
                ),
            ),
            source_url=f"https://drive.google.com/file/d/{external_id}/view",
        )

    def validate_roots(self, token: str, roots: list[str]) -> None:
        for root in roots:
            row = self.metadata(token, root)
            if (
                row.get("trashed")
                or row.get("mimeType") != "application/vnd.google-apps.folder"
            ):
                raise ApplicationError(
                    422, "Google Drive roots must be readable folders"
                )

    def discover(
        self, token: str, roots: list[str]
    ) -> tuple[list[SourceDocument], int]:
        documents, skipped, pending, visited = [], 0, list(roots), set()
        while pending:
            folder = pending.pop()
            if folder in visited:
                continue
            visited.add(folder)
            if len(visited) > 1000:
                raise ApplicationError(
                    422, "Source folder limit exceeded; narrow the roots"
                )
            metadata = self.metadata(token, folder)
            if metadata.get("mimeType") != "application/vnd.google-apps.folder":
                raise ApplicationError(422, "Google Drive roots must be folders")
            page = None
            pages = set()
            while True:
                if page in pages or len(pages) >= 1000:
                    raise ApplicationError(503, "Source pagination limit exceeded")
                pages.add(page)
                params = {
                    "q": f"'{folder}' in parents and trashed = false",
                    "pageSize": 100,
                    "fields": "nextPageToken,files(id,mimeType)",
                    "supportsAllDrives": "true",
                    "includeItemsFromAllDrives": "true",
                }
                if page:
                    params["pageToken"] = page
                rows = self.http.get(BASE, token, params)
                for row in rows.get("files", []):
                    if row["mimeType"] == "application/vnd.google-apps.folder":
                        pending.append(row["id"])
                    else:
                        try:
                            document = self.read(token, row["id"], roots)
                            documents.append(document)
                            if (
                                sum(len(d.text.encode()) for d in documents)
                                > 32 * 1024 * 1024
                            ):
                                raise ApplicationError(
                                    413, "Source text limit exceeded; narrow the roots"
                                )
                        except ApplicationError as error:
                            if error.status == 422:
                                skipped += 1
                            else:
                                raise
                        if len(documents) + skipped > 10000:
                            raise ApplicationError(
                                422, "Source item limit exceeded; narrow the roots"
                            )
                page = rows.get("nextPageToken")
                if not page:
                    break
        return documents, skipped
