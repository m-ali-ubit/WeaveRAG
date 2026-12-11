from fastapi import APIRouter, Request, Response

from app.models.api import LoginInput, OperationView, SessionView
from app.routers.dependencies import ContainerDep, CurrentUser

router = APIRouter(prefix="/api/v1", tags=["sessions"])


@router.post("/dev/login", response_model=SessionView)
def login(body: LoginInput, response: Response, container: ContainerDep) -> SessionView:
    if not container.settings.mock_mode:
        from app.models.errors import ApplicationError

        raise ApplicationError(404, "Demo login is disabled")
    result = container.identity.login(body.subject)
    settings = container.settings
    response.set_cookie(
        "weaverag_session",
        result.token,
        httponly=True,
        samesite="strict",
        secure=settings.public_origin.startswith("https://"),
        max_age=settings.session_hours * 3600,
        path="/",
    )
    return result.view


@router.get("/session", response_model=SessionView)
def session(
    request: Request, user: CurrentUser, container: ContainerDep
) -> SessionView:
    return container.identity.session(request.cookies["weaverag_session"])


@router.post("/logout", response_model=OperationView)
def logout(
    request: Request, response: Response, user: CurrentUser, container: ContainerDep
) -> OperationView:
    container.identity.logout(request.cookies["weaverag_session"])
    response.delete_cookie("weaverag_session", path="/")
    return OperationView(status="signed_out")
