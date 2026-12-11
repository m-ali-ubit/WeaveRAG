import re

from app.models.rag import Answer, CitationRef, Evidence


class DemoExtractiveProvider:
    """No model/network call. Quotes synthetic evidence; never claims AI inference."""

    async def generate(self, question: str, evidence: list[Evidence]) -> Answer:
        if not evidence:
            return Answer(
                status="insufficient_evidence",
                coverage="none",
                answer_markdown="I could not find an answer in your accessible indexed content.",
            )
        terms = set(re.findall(r"\w+", question.lower()))
        excerpts = []
        for item in evidence:
            sentences = re.split(r"(?<=[.!?])\s+", item.text)
            scores = [
                len(terms & set(re.findall(r"\w+", sentence.lower())))
                for sentence in sentences
            ]
            best_score = max(scores)
            # Keep equally relevant rules together, such as both purchasing thresholds.
            selected = [
                sentence
                for sentence, score in zip(sentences, scores)
                if score == best_score
            ][:3]
            excerpts.append(f"{' '.join(selected)} [{item.evidence_id}]")
        return Answer(
            status="answered",
            coverage="sufficient",
            answer_markdown="\n\n".join(excerpts),
            citations=[CitationRef(evidence_id=e.evidence_id) for e in evidence],
            warnings=[
                "Development demo: extracted sentences, not an AI-generated answer."
            ],
        )
