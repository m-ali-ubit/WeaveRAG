from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.models.errors import ApplicationError


def register_errors(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=error.status_code,
            content={
                "error": {
                    "code": f"HTTP_{error.status_code}",
                    "message": error.detail,
                    "request_id": request.state.request_id,
                    "retryable": error.status_code >= 500,
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(
        request: Request, error: RequestValidationError
    ) -> JSONResponse:
        # Pydantic error payloads can contain the rejected input; do not echo it.
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "INVALID_REQUEST",
                    "message": "Request fields are invalid",
                    "request_id": request.state.request_id,
                    "retryable": False,
                }
            },
        )

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, error: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "The request could not be completed",
                    "request_id": request.state.request_id,
                    "retryable": True,
                }
            },
        )

    @app.exception_handler(ApplicationError)
    async def application_error(
        request: Request, error: ApplicationError
    ) -> JSONResponse:
        return await http_error(request, HTTPException(error.status, error.message))
