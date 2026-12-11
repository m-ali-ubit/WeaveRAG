from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def uid() -> str:
    return str(uuid4())


class Base(DeclarativeBase):
    pass


class Workspace(Base):
    __tablename__ = "workspaces"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(100))
    source: Mapped[str] = mapped_column(String(40))
    organization: Mapped[str] = mapped_column(String(200), default="")
    generation: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    active_connection_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    active_provider_id: Mapped[str | None] = mapped_column(String(36), nullable=True)


class Invitation(Base):
    __tablename__ = "workspace_invitations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"))
    email: Mapped[str] = mapped_column(String(320))
    directory_subject: Mapped[str | None] = mapped_column(String(100), nullable=True)
    role: Mapped[str] = mapped_column(String(20))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    generation: Mapped[int] = mapped_column(Integer)
    expires_at: Mapped[float] = mapped_column(Float)
    consumed: Mapped[bool] = mapped_column(Boolean, default=False)


class Credential(Base):
    __tablename__ = "credentials"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"))
    owner_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    purpose: Mapped[str] = mapped_column(String(200), unique=True)
    ciphertext: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class ProviderConfiguration(Base):
    __tablename__ = "provider_configurations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"))
    provider: Mapped[str] = mapped_column(String(30))
    name: Mapped[str] = mapped_column(String(100))
    model: Mapped[str] = mapped_column(String(100))
    credential_id: Mapped[str] = mapped_column(ForeignKey("credentials.id"))
    version: Mapped[int] = mapped_column(Integer, default=1)
    deleted: Mapped[bool] = mapped_column(Boolean, default=False)


class OAuthTransaction(Base):
    __tablename__ = "oauth_transactions"
    state_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"))
    generation: Mapped[int] = mapped_column(Integer)
    intent: Mapped[str] = mapped_column(String(20))
    owner_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    invitation_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    browser_hash: Mapped[str] = mapped_column(String(64))
    verifier: Mapped[str] = mapped_column(String(100))
    nonce: Mapped[str] = mapped_column(String(100))
    expires_at: Mapped[float] = mapped_column(Float)
    consumed: Mapped[bool] = mapped_column(Boolean, default=False)


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(
        ForeignKey("workspaces.id"), default="demo", server_default="demo"
    )
    email: Mapped[str] = mapped_column(String(320), default="", server_default="")
    issuer: Mapped[str] = mapped_column(
        String(300), default="demo", server_default="demo"
    )
    external_subject: Mapped[str] = mapped_column(
        String(300), default="", server_default=""
    )
    credential_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    subject: Mapped[str] = mapped_column(String(100), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(20), default="user")
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class SessionToken(Base):
    __tablename__ = "sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    generation: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    csrf: Mapped[str] = mapped_column(String(100))
    expires_at: Mapped[float] = mapped_column(Float)


class Connection(Base):
    __tablename__ = "source_connections"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(
        ForeignKey("workspaces.id"), default="demo", server_default="demo"
    )
    roots: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    credential_id: Mapped[str | None] = mapped_column(
        ForeignKey("credentials.id"), nullable=True
    )
    connector: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(100))
    namespace: Mapped[str] = mapped_column(String(100))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    scope_generation: Mapped[int] = mapped_column(Integer, default=1)
    egress_approved: Mapped[bool] = mapped_column(Boolean, default=True)


class Grant(Base):
    __tablename__ = "source_grants"
    __table_args__ = (UniqueConstraint("user_id", "connection_id"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    connection_id: Mapped[str] = mapped_column(ForeignKey("source_connections.id"))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    generation: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    selected: Mapped[bool] = mapped_column(Boolean, default=True)


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (UniqueConstraint("connection_id", "namespace", "external_id"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    connection_id: Mapped[str] = mapped_column(ForeignKey("source_connections.id"))
    namespace: Mapped[str] = mapped_column(String(100))
    external_id: Mapped[str] = mapped_column(String(300))
    title: Mapped[str] = mapped_column(String(300))
    source_url: Mapped[str] = mapped_column(String(1000), default="")
    active_revision: Mapped[str | None] = mapped_column(String(36), nullable=True)
    scope_generation: Mapped[int] = mapped_column(Integer, default=1)
    tombstoned: Mapped[bool] = mapped_column(Boolean, default=False)
    egress_approved: Mapped[bool] = mapped_column(Boolean, default=True)


class Revision(Base):
    __tablename__ = "document_revisions"
    __table_args__ = (UniqueConstraint("document_id", "content_hash"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"))
    content_hash: Mapped[str] = mapped_column(String(64))
    state: Mapped[str] = mapped_column(String(20), default="staging")
    pipeline: Mapped[str] = mapped_column(String(40), default="demo-word-v1")


class Chunk(Base):
    __tablename__ = "chunks"
    __table_args__ = (UniqueConstraint("revision_id", "ordinal"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    revision_id: Mapped[str] = mapped_column(ForeignKey("document_revisions.id"))
    ordinal: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    locator: Mapped[str] = mapped_column(String(100))


class Edge(Base):
    __tablename__ = "user_document_edges"
    __table_args__ = (UniqueConstraint("grant_id", "document_id"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    grant_id: Mapped[str] = mapped_column(ForeignKey("source_grants.id"))
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"))


class MockPermission(Base):
    """Separate synthetic source authority: edges never grant access."""

    __tablename__ = "mock_source_permissions"
    __table_args__ = (UniqueConstraint("user_id", "document_id"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"))
    decision: Mapped[str] = mapped_column(String(20), default="allow")


class Conversation(Base):
    __tablename__ = "conversations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(100), default="New conversation")
    created_at: Mapped[float] = mapped_column(Float)


class ChatRequest(Base):
    __tablename__ = "chat_requests"
    __table_args__ = (
        UniqueConstraint("owner_id", "conversation_id", "client_request_id"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"))
    client_request_id: Mapped[str] = mapped_column(String(36))
    body_hash: Mapped[str] = mapped_column(String(64))
    provider_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    provider_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    workspace_generation: Mapped[int] = mapped_column(
        Integer, default=1, server_default="1"
    )
    question: Mapped[str] = mapped_column(Text)
    source_ids: Mapped[list] = mapped_column(JSON, default=list)
    state: Mapped[str] = mapped_column(String(20), default="pending")
    safe_error: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[float] = mapped_column(Float)


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"))
    request_id: Mapped[str] = mapped_column(ForeignKey("chat_requests.id"), unique=True)
    body: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[float] = mapped_column(Float)


class Dependency(Base):
    __tablename__ = "message_dependencies"
    __table_args__ = (UniqueConstraint("message_id", "evidence_id"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    message_id: Mapped[str] = mapped_column(ForeignKey("messages.id"))
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"))
    revision_id: Mapped[str] = mapped_column(ForeignKey("document_revisions.id"))
    chunk_id: Mapped[str] = mapped_column(ForeignKey("chunks.id"))
    grant_id: Mapped[str] = mapped_column(ForeignKey("source_grants.id"))
    grant_generation: Mapped[int] = mapped_column(Integer)
    evidence_id: Mapped[str] = mapped_column(String(20))


class SyncJob(Base):
    __tablename__ = "sync_jobs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    grant_id: Mapped[str] = mapped_column(ForeignKey("source_grants.id"))
    grant_generation: Mapped[int] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(String(20), default="pending")
    created_at: Mapped[float] = mapped_column(Float)
    safe_error: Mapped[str | None] = mapped_column(String(100), nullable=True)


class Outbox(Base):
    __tablename__ = "outbox_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    job_id: Mapped[str] = mapped_column(ForeignKey("sync_jobs.id"), unique=True)
    dispatched: Mapped[bool] = mapped_column(Boolean, default=False)


class Audit(Base):
    __tablename__ = "audit_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    actor_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(80))
    object_id: Mapped[str] = mapped_column(String(36))
    result: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[float] = mapped_column(Float)
