from app.models.api import AnswerView, CitationView, DemoDocumentView
from app.models.errors import AccessUnavailable, ResourceUnavailable
from app.operations.authorization import AuthorizationOperations
from app.ports.rag import RagRepository


class DisclosureOperations:
    def __init__(
        self, repository: RagRepository, authorization: AuthorizationOperations
    ) -> None:
        self.repository = repository
        self.authorization = authorization

    async def disclose(self, user_id: str, message_id: str) -> AnswerView:
        message = await self.repository.message_snapshot(user_id, message_id)
        if not message:
            raise AccessUnavailable
        for dep in message.dependencies:
            if not await self.authorization.authorized(user_id, dep.candidate):
                raise AccessUnavailable
        citations = await self.repository.citation_records(message)
        return AnswerView(
            **{
                **message.answer.model_dump(),
                "citations": citations,
                "message_id": message.id,
            }
        )

    async def citation(self, user_id: str, citation_id: str) -> CitationView:
        message_id = await self.repository.citation_message_id(citation_id)
        if not message_id:
            raise ResourceUnavailable
        try:
            answer = await self.disclose(user_id, message_id)
        except AccessUnavailable:
            raise ResourceUnavailable from None
        item = next((item for item in answer.citations if item.id == citation_id), None)
        if not item:
            raise ResourceUnavailable
        return item

    async def feedback(self, user_id: str, message_id: str, rating: str) -> None:
        try:
            await self.disclose(user_id, message_id)
        except AccessUnavailable:
            raise ResourceUnavailable from None
        await self.repository.record_feedback(user_id, message_id, rating)

    async def demo_documents(self, user_id: str) -> list[DemoDocumentView]:
        output = []
        for row in await self.repository.demo_documents(user_id):
            allowed = bool(
                row.candidate
                and await self.authorization.authorized(user_id, row.candidate)
            )
            output.append(
                DemoDocumentView(
                    id=row.id,
                    title=row.title if allowed else "Unavailable document",
                    decision=row.decision,
                )
            )
        return output
