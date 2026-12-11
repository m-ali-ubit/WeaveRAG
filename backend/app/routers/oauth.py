import secrets

from fastapi import APIRouter, Request, Response
from fastapi.responses import RedirectResponse

from app.routers.dependencies import ContainerDep

router = APIRouter(prefix="/api/v1/oauth", tags=["sign-in"])


@router.get("/start")
def start(
    request: Request,
    response: Response,
    workspace: str,
    container: ContainerDep,
    invite: str | None = None,
):
    browser = secrets.token_urlsafe(32)
    result = container.oauth.start(workspace, "signin", invite, browser)
    response.set_cookie(
        "weaverag_oauth",
        browser,
        httponly=True,
        secure=container.settings.public_origin.startswith("https://"),
        samesite="lax",
        max_age=600,
        path="/api/v1/oauth",
    )
    return result


@router.get("/callback")
def callback(
    request: Request,
    container: ContainerDep,
    state: str = "",
    code: str = "",
    error: str = "",
):
    if error or not state or not code:
        response = RedirectResponse(
            container.settings.public_origin + "/?signin_error=cancelled",
            status_code=303,
        )
    else:
        from app.models.errors import ApplicationError

        try:
            result = container.oauth.callback(
                state, code, request.cookies.get("weaverag_oauth", "")
            )
            response = RedirectResponse(
                container.settings.public_origin + "/", status_code=303
            )
            response.set_cookie(
                "weaverag_session",
                result.token,
                httponly=True,
                samesite="strict",
                secure=container.settings.public_origin.startswith("https://"),
                max_age=container.settings.session_hours * 3600,
                path="/",
            )
        except ApplicationError:
            response = RedirectResponse(
                container.settings.public_origin + "/?signin_error=failed",
                status_code=303,
            )
    response.delete_cookie("weaverag_oauth", path="/api/v1/oauth")
    return response
