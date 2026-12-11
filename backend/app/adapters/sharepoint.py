from urllib.parse import quote

import httpx

from app.adapters.parsing import SUPPORTED_BINARY, parse_document
from app.adapters.source_http import SourceHTTP
from app.models.connections import SourceDocument
from app.models.errors import ApplicationError

BASE = "https://graph.microsoft.com/v1.0"


class SharePointSource:
    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        self.http = SourceHTTP(transport)

    @staticmethod
    def item_url(external_id: str) -> str:
        parts = external_id.split(":", 1)
        if len(parts) != 2 or not all(parts):
            raise ApplicationError(422, "SharePoint roots use drive-id:item-id")
        return (
            f"{BASE}/drives/{quote(parts[0], safe='')}/items/{quote(parts[1], safe='')}"
        )

    def metadata(self, token: str, external_id: str) -> dict:
        return self.http.get(
            self.item_url(external_id),
            token,
            {"$select": "id,name,file,folder,parentReference,webUrl"},
        )

    def inside(
        self, token: str, external_id: str, roots: list[str], metadata: dict
    ) -> bool:
        current, row, seen = external_id, metadata, set()
        for _ in range(50):
            if current in roots:
                return True
            if current in seen:
                return False
            seen.add(current)
            parent = row.get("parentReference", {})
            if not parent.get("id") or not parent.get("driveId"):
                return False
            current = f"{parent['driveId']}:{parent['id']}"
            row = self.metadata(token, current)
        raise ApplicationError(503, "Source ancestry could not be verified")

    def read(self, token: str, external_id: str, roots: list[str]) -> SourceDocument:
        row = self.metadata(token, external_id)
        if not self.inside(token, external_id, roots, row):
            raise ApplicationError(
                403, "Document is outside the configured source roots"
            )
        mime = row.get("file", {}).get("mimeType", "")
        if not (
            mime.startswith("text/")
            or mime in {"application/json", "application/xml"} | SUPPORTED_BINARY
        ):
            raise ApplicationError(422, "This document format is not supported yet")
        raw = self.http.get(
            self.item_url(external_id) + "/content", token, content=True
        )
        return SourceDocument(
            external_id=external_id,
            title=row.get("name", external_id),
            text=parse_document(
                raw,
                (
                    "text/plain"
                    if mime == "application/vnd.google-apps.document"
                    else mime
                ),
            ),
            source_url=row.get("webUrl", ""),
        )

    def validate_roots(self, token: str, roots: list[str]) -> None:
        for root in roots:
            if "folder" not in self.metadata(token, root):
                raise ApplicationError(422, "SharePoint roots must be readable folders")

    def discover(
        self, token: str, roots: list[str]
    ) -> tuple[list[SourceDocument], int]:
        documents, skipped, pending, seen = [], 0, list(roots), set()
        while pending:
            folder = pending.pop()
            if folder in seen:
                continue
            seen.add(folder)
            if len(seen) > 1000:
                raise ApplicationError(
                    422, "Source folder limit exceeded; narrow the roots"
                )
            if "folder" not in self.metadata(token, folder):
                raise ApplicationError(422, "SharePoint roots must be folders")
            url = self.item_url(folder) + "/children?$top=100"
            pages = 0
            while url:
                pages += 1
                if pages > 1000 or not url.startswith(BASE + "/"):
                    raise ApplicationError(
                        503, "Source pagination could not be verified"
                    )
                rows = self.http.get(url, token)
                for row in rows.get("value", []):
                    ref = folder.split(":", 1)[0] + ":" + row["id"]
                    if "folder" in row:
                        pending.append(ref)
                    elif "file" in row:
                        try:
                            documents.append(self.read(token, ref, roots))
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
                url = rows.get("@odata.nextLink", "")
        return documents, skipped
