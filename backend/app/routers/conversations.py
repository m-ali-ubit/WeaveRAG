from fastapi import APIRouter

from app.models.api import ConversationView, HistoryView, OperationView, RequestView
from app.models.rag import ChatInput, ConversationInput
from app.routers.dependencies import ContainerDep, CurrentUser

router = APIRouter(prefix="/api/v1/conversations", tags=["conversations"])


@router.post("", response_model=ConversationView, status_code=201)
def create_conversation(
    body: ConversationInput, user: CurrentUser, container: ContainerDep
) -> ConversationView:
    return container.conversations.create(user.id, body.title)


@router.get("", response_model=list[ConversationView])
def conversations(user: CurrentUser, container: ContainerDep) -> list[ConversationView]:
    return container.conversations.list_owned(user.id)


@router.get("/{conversation_id}", response_model=HistoryView)
async def history(
    conversation_id: str, user: CurrentUser, container: ContainerDep
) -> HistoryView:
    return await container.conversations.history(user.id, conversation_id)


@router.delete("/{conversation_id}", response_model=OperationView)
def remove_conversation(
    conversation_id: str, user: CurrentUser, container: ContainerDep
) -> OperationView:
    container.conversations.delete(user.id, conversation_id)
    return OperationView(status="deleted")


@router.post("/{conversation_id}/requests", response_model=RequestView, status_code=202)
def start_request(
    conversation_id: str, body: ChatInput, user: CurrentUser, container: ContainerDep
) -> RequestView:
    return container.conversations.start_request(user.id, conversation_id, body)
