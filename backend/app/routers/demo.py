from fastapi import APIRouter

from app.models.api import DemoAccessInput, DemoDocumentView, OperationView
from app.routers.dependencies import ContainerDep, CurrentUser

router = APIRouter(prefix="/api/v1/dev", tags=["development"])


@router.post("/jobs/{job_id}/run", response_model=OperationView)
def run_job(job_id: str, user: CurrentUser, container: ContainerDep) -> OperationView:
    container.grants.run_demo_job(user.id, job_id)
    return OperationView(status="processed")


@router.get("/documents", response_model=list[DemoDocumentView])
async def demo_documents(
    user: CurrentUser, container: ContainerDep
) -> list[DemoDocumentView]:
    return await container.rag.disclosure.demo_documents(user.id)


@router.put("/documents/{document_id}/access", response_model=OperationView)
def demo_access(
    document_id: str, body: DemoAccessInput, user: CurrentUser, container: ContainerDep
) -> OperationView:
    container.demo.update_access(user.id, document_id, body.decision)
    return OperationView(status="updated")
