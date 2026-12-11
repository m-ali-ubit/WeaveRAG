import hashlib

from app.models.api import ConversationView, HistoryView, RequestView, TurnView
from app.models.errors import AccessUnavailable, ApplicationError
from app.models.rag import ChatInput
from app.operations.disclosure import DisclosureOperations
from app.ports.conversations import ConversationRepository, HistoryRepository


class ConversationOperations:
    def __init__(
        self,
        repository: ConversationRepository,
        disclosure: DisclosureOperations,
        history_repository: HistoryRepository,
    ) -> None:
        self.repository = repository
        self.history_repository = history_repository
        self.disclosure = disclosure

    def create(self, owner_id: str, title: str) -> ConversationView:
        return self.repository.create(owner_id, title)

    def list_owned(self, owner_id: str) -> list[ConversationView]:
        return self.repository.list_owned(owner_id)

    def delete(self, owner_id: str, conversation_id: str) -> None:
        self.repository.delete_owned(owner_id, conversation_id)

    def start_request(
        self, owner_id: str, conversation_id: str, body: ChatInput
    ) -> RequestView:
        if not body.question.strip():
            raise ApplicationError(422, "Question cannot be empty")
        body_hash = hashlib.sha256(body.model_dump_json().encode()).hexdigest()
        chat = self.repository.start_request(owner_id, conversation_id, body, body_hash)
        return RequestView(
            request_id=chat.id,
            events_path=f"/api/v1/chat-requests/{chat.id}/events",
            state=chat.state,
        )

    def own_request(self, owner_id: str, request_id: str) -> None:
        self.repository.own_request(owner_id, request_id)

    def cancel(self, owner_id: str, request_id: str) -> None:
        self.repository.cancel_owned_request(owner_id, request_id)

    async def history(self, owner_id: str, conversation_id: str) -> HistoryView:
        conversation, turns = await self.history_repository.history(
            owner_id, conversation_id
        )
        output = []
        for turn in turns:
            answer, unavailable = None, False
            if turn.message_id:
                try:
                    answer = await self.disclosure.disclose(owner_id, turn.message_id)
                except AccessUnavailable:
                    unavailable = True
            output.append(
                TurnView(
                    request_id=turn.id,
                    question=turn.question,
                    state=turn.state,
                    answer=answer,
                    unavailable=unavailable,
                )
            )
        return HistoryView(id=conversation.id, title=conversation.title, turns=output)
