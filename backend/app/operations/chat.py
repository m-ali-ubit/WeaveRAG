from app.models.errors import AccessUnavailable, InvalidAnswer
from app.models.rag import Answer, Evidence
from app.models.records import Candidate, RequestSnapshot
from app.operations.authorization import AuthorizationOperations
from app.operations.disclosure import DisclosureOperations
from app.operations.retrieval import RetrievalOperations, validate_answer
from app.ports.providers import GenerationProvider, SourceConnector
from app.ports.rag import RagRepository


class ChatOperations:
    """Request orchestration; persistence, retrieval, and disclosure are collaborators."""

    def __init__(
        self,
        repository: RagRepository,
        connector: SourceConnector,
        provider: GenerationProvider,
    ) -> None:
        self.repository = repository
        self.connector = connector
        self.provider = provider
        self.authorization = AuthorizationOperations(repository, connector)
        self.retrieval = RetrievalOperations(repository, self.authorization)
        self.disclosure = DisclosureOperations(repository, self.authorization)

    async def authorized(
        self,
        user_id: str,
        document_id: str,
        grant_id: str,
        generation: int,
        revision_id: str,
        diagnostics: list[str] | None = None,
    ) -> bool:
        return await self.authorization.authorized(
            user_id,
            Candidate(document_id, revision_id, grant_id, generation),
            diagnostics,
        )

    async def candidate_evidence(
        self,
        user_id: str,
        question: str,
        source_ids: list[str],
        diagnostics: list[str] | None = None,
    ) -> list[Evidence]:
        return await self.retrieval.candidate_evidence(
            user_id, question, source_ids, diagnostics
        )

    async def gate(self, user_id: str, evidence: list[Evidence]) -> None:
        await self.authorization.gate(user_id, evidence)

    async def process(self, request_id: str) -> None:
        chat = await self.repository.claim_pending_request(request_id)
        if not chat:
            return
        try:
            diagnostics = []
            evidence = await self.candidate_evidence(
                chat.owner_id, chat.question, list(chat.source_ids), diagnostics
            )
            await self.gate(chat.owner_id, evidence)
            current = await self.repository.request_snapshot(request_id)
            if not current or current.state != "running":
                return
            generation_provider, provider_snapshot = (
                await self.provider.for_request(request_id)
                if hasattr(self.provider, "for_request")
                else (self.provider, None)
            )
            answer = (
                await generation_provider.generate(chat.question, evidence)
                if evidence
                else Answer(
                    status="insufficient_evidence",
                    coverage="none",
                    answer_markdown="I could not find an answer in your accessible indexed content.",
                )
            )
            if diagnostics:
                answer.warnings.append(
                    "Some connected content could not be checked. Results may be incomplete."
                )
                if evidence:
                    answer.status, answer.coverage = "partial", "partial"
            validate_answer(answer, evidence)
            await self.gate(chat.owner_id, evidence)
            if hasattr(self.provider, "validate_snapshot"):
                await self.provider.validate_snapshot(provider_snapshot)
            await self.repository.persist_answer_with_lineage(
                request_id, answer, evidence
            )
        except Exception as error:
            # Final supervision boundary: never release a provider draft after failure.
            code = (
                "SOURCE_ACCESS_UNAVAILABLE"
                if isinstance(error, AccessUnavailable)
                else (
                    "INVALID_ANSWER"
                    if isinstance(error, InvalidAnswer)
                    else "REQUEST_FAILED"
                )
            )
            await self.repository.fail_running_request(request_id, code)

    async def disclose(self, user_id: str, message_id: str) -> dict:
        """Compatibility facade for callers expecting the original dictionary result."""
        return (await self.disclosure.disclose(user_id, message_id)).model_dump()

    async def state(self, request_id: str) -> RequestSnapshot | None:
        return await self.repository.request_snapshot(request_id)

    validate_answer = staticmethod(validate_answer)
