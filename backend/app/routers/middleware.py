from collections.abc import Awaitable, Callable
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from app.config import Settings


def register_middleware(app: FastAPI, settings: Settings) -> None:
    @app.middleware("http")
    async def boundaries(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if not settings.mock_mode and request.url.path.startswith("/api/v1/dev/"):
            return JSONResponse(
                status_code=404,
                content={"error": {"message": "Development endpoints are disabled"}},
            )
        request_id = str(uuid4())
        request.state.request_id = request_id
        origin = request.headers.get("origin")
        if (
            request.method not in {"GET", "HEAD", "OPTIONS"}
            and origin
            and origin != settings.public_origin
        ):
            return JSONResponse(
                status_code=403,
                content={
                    "error": {
                        "code": "ORIGIN_REJECTED",
                        "message": "Request origin rejected",
                        "request_id": request_id,
                        "retryable": False,
                    }
                },
            )
        try:
            content_length = int(request.headers.get("content-length", "0") or "0")
        except ValueError:
            content_length = 32769
        if content_length > 32768:
            return JSONResponse(
                status_code=413,
                content={
                    "error": {
                        "code": "REQUEST_TOO_LARGE",
                        "message": "Request too large",
                        "request_id": request_id,
                        "retryable": False,
                    }
                },
            )
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response
