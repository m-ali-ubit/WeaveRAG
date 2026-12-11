from typing import Annotated, cast

from fastapi import Depends, Request

from app.models.identity import Principal
from app.operations.context import OperationContainer


def get_container(request: Request) -> OperationContainer:
    return cast(OperationContainer, request.app.state.container)


ContainerDep = Annotated[OperationContainer, Depends(get_container)]


def authenticate(request: Request, container: ContainerDep) -> Principal:
    return container.identity.authenticate(
        request.cookies.get("weaverag_session", ""),
        request.headers.get("x-csrf-token", ""),
        request.method not in {"GET", "HEAD", "OPTIONS"},
    )


CurrentUser = Annotated[Principal, Depends(authenticate)]


def require_admin(user: CurrentUser, container: ContainerDep) -> Principal:
    return container.identity.require_admin(user)


Administrator = Annotated[Principal, Depends(require_admin)]
