import re

from app.models.errors import InvalidAnswer
from app.models.rag import Answer, Evidence
from app.operations.authorization import AuthorizationOperations
from app.ports.rag import RagRepository

STOPWORDS = frozenset(
    {
        "the",
        "a",
        "an",
        "what",
        "is",
        "are",
        "how",
        "to",
        "of",
        "for",
        "and",
        "our",
        "do",
        "in",
    }
)


class RetrievalOperations:
    def __init__(
        self, repository: RagRepository, authorization: AuthorizationOperations
    ) -> None:
        self.repository = repository
        self.authorization = authorization

    async def candidate_evidence(
        self,
        user_id: str,
        question: str,
        source_ids: list[str],
        diagnostics: list[str] | None = None,
    ) -> list[Evidence]:
        candidates = await self.repository.candidate_identifiers(
            user_id, tuple(source_ids), 20
        )
        terms = set(re.findall(r"\w+", question.lower())) - STOPWORDS
        ranked = []
        for candidate in candidates:
            if not await self.authorization.authorized(user_id, candidate, diagnostics):
                continue
            for chunk in await self.repository.chunk_snapshots(candidate):
                score = len(terms & set(re.findall(r"\w+", chunk.text.lower())))
                if score:
                    ranked.append(
                        (
                            score,
                            Evidence(
                                evidence_id="pending",
                                document_id=candidate.document_id,
                                revision_id=candidate.revision_id,
                                chunk_id=chunk.id,
                                grant_id=candidate.grant_id,
                                grant_generation=candidate.grant_generation,
                                text=chunk.text,
                                title=chunk.title,
                                locator=chunk.locator,
                                source_url=chunk.source_url,
                            ),
                        )
                    )
        ranked.sort(key=lambda item: (-item[0], item[1].chunk_id))
        evidence = [entry[1] for entry in ranked[:6]]
        for ordinal, item in enumerate(evidence, 1):
            item.evidence_id = f"E{ordinal}"
        return evidence


def validate_answer(answer: Answer, evidence: list[Evidence]) -> None:
    valid = {item.evidence_id for item in evidence}
    cited = {citation.evidence_id for citation in answer.citations}
    inline = set(re.findall(r"\[(E\d+)\]", answer.answer_markdown))
    if (
        not cited <= valid
        or not inline <= cited
        or cited != inline
        or (answer.status in {"answered", "partial"} and not cited)
    ):
        raise InvalidAnswer
    if re.search(r"<[^>]+>|https?://|\]\(", answer.answer_markdown):
        raise InvalidAnswer
