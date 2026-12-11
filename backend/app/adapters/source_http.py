import time
from urllib.parse import urlparse

import httpx

from app.models.errors import ApplicationError

MAX_DOCUMENT_BYTES = 8 * 1024 * 1024


class SourceHTTP:
    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        self.transport = transport

    def get(
        self,
        url: str,
        token: str = "",
        params: dict | None = None,
        content: bool = False,
        redirects: int = 0,
    ) -> dict | bytes:
        parsed = urlparse(url)
        authorized_host = parsed.hostname in {
            "www.googleapis.com",
            "graph.microsoft.com",
        }
        if parsed.scheme != "https" or (token and not authorized_host):
            raise ApplicationError(503, "Unapproved source URL")
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        try:
            with httpx.Client(
                timeout=20, transport=self.transport, follow_redirects=False
            ) as client:
                for attempt in range(3):
                    with client.stream(
                        "GET", url, params=params, headers=headers
                    ) as response:
                        if response.status_code in {429, 503} and attempt < 2:
                            time.sleep(0.2 * (attempt + 1))
                            continue
                        if response.status_code in {401, 403, 404}:
                            raise ApplicationError(
                                403, "Source content is not accessible"
                            )
                        if content and response.status_code in {
                            301,
                            302,
                            303,
                            307,
                            308,
                        }:
                            if redirects >= 3:
                                raise ApplicationError(503, "Too many source redirects")
                            target = response.headers.get("location", "")
                            host = urlparse(target).hostname or ""
                            if not (
                                host.endswith(".sharepoint.com")
                                or host.endswith(".1drv.com")
                            ):
                                raise ApplicationError(
                                    503, "Unapproved content download URL"
                                )
                            return self.get(
                                target, content=True, redirects=redirects + 1
                            )
                        response.raise_for_status()
                        result = bytearray()
                        for chunk in response.iter_bytes():
                            result.extend(chunk)
                            if len(result) > MAX_DOCUMENT_BYTES:
                                raise ApplicationError(
                                    422, "Source content exceeds the supported size"
                                )
                        if content:
                            return bytes(result)
                        import json

                        return json.loads(result)
                raise ApplicationError(503, "Source is temporarily unavailable")
        except (httpx.HTTPError, ValueError, TypeError):
            raise ApplicationError(503, "Source is temporarily unavailable") from None


def text_content(raw: bytes) -> str:
    try:
        value = raw.decode("utf-8-sig")
        if "\0" in value:
            raise ValueError("Binary content")
        return value
    except (UnicodeDecodeError, ValueError):
        raise ApplicationError(
            422, "Only UTF-8 text and supported document exports can be indexed"
        ) from None
