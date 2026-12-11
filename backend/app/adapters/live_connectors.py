from asyncer import asyncify

from app.models.errors import ApplicationError
from app.models.rag import AccessVerdict, Decision, SourceRef
from app.operations.credentials import TokenOperations
from app.ports.connections import ConnectionRepository, DocumentSource
from app.ports.providers import SourceConnector


class DelegatedSourceConnector:
    def __init__(
        self,
        repository: ConnectionRepository,
        tokens: TokenOperations,
        sources: dict[str, DocumentSource],
        demo: SourceConnector,
    ) -> None:
        self.repository, self.tokens, self.sources, self.demo = (
            repository,
            tokens,
            sources,
            demo,
        )

    async def check_read_access(self, user_id: str, ref: SourceRef) -> AccessVerdict:
        if await asyncify(self.repository.is_demo)(user_id, ref.connection_id):
            return await self.demo.check_read_access(user_id, ref)
        return await asyncify(self._check)(user_id, ref)

    def _check(self, user_id: str, ref: SourceRef) -> AccessVerdict:
        try:
            context = self.repository.context(user_id, ref.connection_id)
            if context["organization"] != ref.namespace:
                return AccessVerdict(
                    decision=Decision.DENY, reason="Source identity mismatch"
                )
            self.sources[context["source"]].read(
                self.tokens.token(context), ref.external_id, context["roots"]
            )
            # Root/member removal races are caught by the DB authorization predicate after this call.
            return AccessVerdict(
                decision=Decision.ALLOW,
                reason="Delegated content read succeeded",
                proof_method="delegated_content_read",
            )
        except ApplicationError as error:
            return AccessVerdict(
                decision=Decision.DENY if error.status == 403 else Decision.UNKNOWN,
                reason="Source access could not be confirmed",
                proof_method="delegated_content_read",
            )
        except Exception:
            return AccessVerdict(
                decision=Decision.UNKNOWN,
                reason="Source access could not be confirmed",
                proof_method="delegated_content_read",
            )
