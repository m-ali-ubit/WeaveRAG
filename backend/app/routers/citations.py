from fastapi import APIRouter

from app.models.api import CitationView, FeedbackInput, OperationView
from app.routers.dependencies import ContainerDep, CurrentUser

router = APIRouter(prefix="/api/v1", tags=["evidence"])


@router.get("/citations/{citation_id}", response_model=CitationView)
async def citation(
    citation_id: str, user: CurrentUser, container: ContainerDep
) -> CitationView:
    return await container.rag.disclosure.citation(user.id, citation_id)


@router.post("/messages/{message_id}/feedback", response_model=OperationView)
async def feedback(
    message_id: str, body: FeedbackInput, user: CurrentUser, container: ContainerDep
) -> OperationView:
    await container.rag.disclosure.feedback(user.id, message_id, body.rating)
    return OperationView(status="recorded")
