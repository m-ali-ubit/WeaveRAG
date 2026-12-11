from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class LoginInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    subject: Literal["alice", "bob", "admin"]


class UserView(BaseModel):
    id: str
    name: str
    role: str


class WorkspaceView(BaseModel):
    id: str
    name: str
    source: str
    organization: str
    generation: int


class SessionView(BaseModel):
    user: UserView
    workspace: WorkspaceView
    csrf_token: str
    mode: str


class ConversationView(BaseModel):
    id: str
    title: str
    created_at: float


class CitationView(BaseModel):
    id: str
    evidence_id: str
    title: str
    locator: str
    source_url: str
    excerpt: str


class AnswerView(BaseModel):
    status: str
    answer_markdown: str
    coverage: str
    warnings: list[str]
    citations: list[CitationView]
    message_id: str


class TurnView(BaseModel):
    request_id: str
    question: str
    state: str
    answer: AnswerView | None = None
    unavailable: bool = False


class HistoryView(BaseModel):
    id: str
    title: str
    turns: list[TurnView]


class RequestView(BaseModel):
    request_id: str
    events_path: str
    state: str


class SourceView(BaseModel):
    id: str
    name: str
    eligible: bool
    status: str
    reason: str


class GrantView(BaseModel):
    id: str
    connection_id: str
    name: str
    connector: str
    active: bool
    selected: bool
    generation: int


class ModelView(BaseModel):
    id: str
    name: str
    provider: str
    development_only: bool


class SelectionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    selected: bool


class DemoAccessInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["allow", "deny", "unknown"]


class DemoDocumentView(BaseModel):
    id: str
    title: str
    decision: str


class JobView(BaseModel):
    id: str
    state: str
    created_at: float
    safe_error: str | None


class AuditView(BaseModel):
    id: str
    action: str
    object_id: str
    result: str
    created_at: float


class OperationView(BaseModel):
    status: str


class ProviderStatus(BaseModel):
    id: str
    name: str
    status: str
    reason: str


class FeedbackInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rating: Literal["helpful", "unhelpful"]


class SyncView(BaseModel):
    job_id: str
    state: str


class PageQuery(BaseModel):
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=25, ge=1, le=100)
