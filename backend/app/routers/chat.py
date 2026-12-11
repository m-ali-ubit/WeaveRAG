import asyncio
from collections.abc import AsyncIterable

from fastapi import APIRouter, Depends, Request
from fastapi.sse import EventSourceResponse, ServerSentEvent

from app.models.api import OperationView
from app.models.errors import AccessUnavailable
from app.routers.dependencies import ContainerDep, CurrentUser

router = APIRouter(prefix="/api/v1/chat-requests", tags=["chat"])


def ensure_owned_request(
    request_id: str, user: CurrentUser, container: ContainerDep
) -> None:
    # Dependencies execute before native SSE begins sending response headers.
    container.conversations.own_request(user.id, request_id)


@router.get(
    "/{request_id}/events",
    response_class=EventSourceResponse,
    dependencies=[Depends(ensure_owned_request)],
    responses={200: {"content": {"text/event-stream": {}}}},
)
async def events(
    request_id: str, request: Request, user: CurrentUser, container: ContainerDep
) -> AsyncIterable[ServerSentEvent]:
    yield ServerSentEvent(event="started", data={"request_id": request_id})
    yield ServerSentEvent(
        event="stage", data={"stage": "Checking access and preparing evidence"}
    )
    await container.rag.process(request_id)
    chat = None
    for _ in range(100):
        chat = await container.rag.state(request_id)
        if not chat:
            yield ServerSentEvent(event="failed", data={"code": "RESOURCE_UNAVAILABLE"})
            return
        if chat.state != "running":
            break
        if await request.is_disconnected():
            return
        await asyncio.sleep(0.1)
    if chat and chat.state == "completed" and chat.message_id:
        try:
            answer = await container.rag.disclose(user.id, chat.message_id)
        except AccessUnavailable:
            yield ServerSentEvent(
                event="failed", data={"code": "SOURCE_ACCESS_UNAVAILABLE"}
            )
            return
        yield ServerSentEvent(event="completed", data=answer)
    elif chat and chat.state == "cancelled":
        yield ServerSentEvent(event="cancelled", data={"request_id": request_id})
    else:
        yield ServerSentEvent(
            event="failed", data={"code": chat.safe_error or "REQUEST_UNAVAILABLE"}
        )


@router.post("/{request_id}/cancel", response_model=OperationView)
def cancel(
    request_id: str, user: CurrentUser, container: ContainerDep
) -> OperationView:
    container.conversations.cancel(user.id, request_id)
    return OperationView(status="cancelled")
