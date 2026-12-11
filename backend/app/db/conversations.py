import time

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.db.audit import audit
from app.db.models import (
    ChatRequest,
    Conversation,
    Dependency,
    Message,
    ProviderConfiguration,
    User,
    Workspace,
)
from app.db.rag import request_snapshot
from app.models.api import ConversationView
from app.models.errors import ApplicationError, ResourceUnavailable
from app.models.rag import ChatInput
from app.models.records import RequestSnapshot


def own_conversation(db: Session, owner_id: str, conversation_id: str) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if not conversation or conversation.owner_id != owner_id:
        raise ResourceUnavailable
    return conversation


def own_request(db: Session, owner_id: str, request_id: str) -> ChatRequest:
    chat = db.get(ChatRequest, request_id)
    if not chat or chat.owner_id != owner_id:
        raise ResourceUnavailable
    return chat


def conversation_view(conversation: Conversation) -> ConversationView:
    return ConversationView(
        id=conversation.id, title=conversation.title, created_at=conversation.created_at
    )


class SqlConversationRepository:
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self.sessions = sessions

    def create(self, owner_id: str, title: str) -> ConversationView:
        with self.sessions.begin() as db:
            conversation = Conversation(
                owner_id=owner_id, title=title, created_at=time.time()
            )
            db.add(conversation)
            db.flush()
            return conversation_view(conversation)

    def list_owned(self, owner_id: str) -> list[ConversationView]:
        with self.sessions() as db:
            return [
                conversation_view(row)
                for row in db.scalars(
                    select(Conversation)
                    .where(Conversation.owner_id == owner_id)
                    .order_by(Conversation.created_at.desc())
                    .limit(100)
                )
            ]

    def history(
        self, owner_id: str, conversation_id: str
    ) -> tuple[ConversationView, list[RequestSnapshot]]:
        with self.sessions() as db:
            conversation = own_conversation(db, owner_id, conversation_id)
            turns = [
                request_snapshot(db, chat)
                for chat in db.scalars(
                    select(ChatRequest)
                    .where(ChatRequest.conversation_id == conversation_id)
                    .order_by(ChatRequest.created_at)
                    .limit(100)
                )
            ]
            return conversation_view(conversation), turns

    def delete_owned(self, owner_id: str, conversation_id: str) -> None:
        with self.sessions.begin() as db:
            conversation = own_conversation(db, owner_id, conversation_id)
            message_ids = select(Message.id).where(
                Message.conversation_id == conversation_id
            )
            db.execute(delete(Dependency).where(Dependency.message_id.in_(message_ids)))
            db.execute(
                delete(Message).where(Message.conversation_id == conversation_id)
            )
            db.execute(
                delete(ChatRequest).where(
                    ChatRequest.conversation_id == conversation_id
                )
            )
            db.delete(conversation)
            audit(db, owner_id, "conversation.delete", conversation_id)

    def start_request(
        self, owner_id: str, conversation_id: str, body: ChatInput, body_hash: str
    ) -> RequestSnapshot:
        try:
            with self.sessions.begin() as db:
                own_conversation(db, owner_id, conversation_id)
                user = db.get(User, owner_id)
                workspace = db.get(Workspace, user.workspace_id)
                provider = None
                if workspace.source == "demo":
                    if body.model_profile_id not in {"active", "demo-extractive"}:
                        raise ApplicationError(
                            409, "Model profile is not approved or available"
                        )
                else:
                    if body.model_profile_id != "active":
                        raise ApplicationError(409, "Use the active workspace model")
                    provider = (
                        db.get(ProviderConfiguration, workspace.active_provider_id)
                        if workspace.active_provider_id
                        else None
                    )
                    if (
                        not provider
                        or provider.deleted
                        or provider.workspace_id != workspace.id
                    ):
                        raise ApplicationError(
                            409, "An administrator must activate an AI provider"
                        )
                    if not workspace.active_connection_id or not user.credential_id:
                        raise ApplicationError(
                            409,
                            "Connect the document source and your source identity first",
                        )
                existing = db.scalar(
                    select(ChatRequest).where(
                        ChatRequest.owner_id == owner_id,
                        ChatRequest.conversation_id == conversation_id,
                        ChatRequest.client_request_id == str(body.client_request_id),
                    )
                )
                if existing:
                    if existing.body_hash != body_hash:
                        raise ApplicationError(
                            409,
                            "Idempotency key was already used for a different request",
                        )
                    return request_snapshot(db, existing)
                pending = db.scalar(
                    select(ChatRequest.id)
                    .where(
                        ChatRequest.owner_id == owner_id,
                        ChatRequest.state.in_(["pending", "running"]),
                    )
                    .limit(1)
                )
                if pending:
                    raise ApplicationError(
                        429, "Finish or cancel the active request first"
                    )
                chat = ChatRequest(
                    owner_id=owner_id,
                    conversation_id=conversation_id,
                    client_request_id=str(body.client_request_id),
                    body_hash=body_hash,
                    provider_id=provider.id if provider else None,
                    provider_version=provider.version if provider else None,
                    workspace_generation=workspace.generation,
                    question=body.question,
                    source_ids=body.source_connection_ids,
                    created_at=time.time(),
                )
                db.add(chat)
                db.flush()
                return request_snapshot(db, chat)
        except IntegrityError:
            raise ApplicationError(
                409, "Request conflict; retry with the same idempotency key"
            ) from None

    def own_request(self, owner_id: str, request_id: str) -> None:
        with self.sessions() as db:
            own_request(db, owner_id, request_id)

    def cancel_owned_request(self, owner_id: str, request_id: str) -> None:
        with self.sessions.begin() as db:
            own_request(db, owner_id, request_id)
            db.execute(
                update(ChatRequest)
                .where(
                    ChatRequest.id == request_id,
                    ChatRequest.owner_id == owner_id,
                    ChatRequest.state.in_(["pending", "running"]),
                )
                .values(state="cancelled")
            )
