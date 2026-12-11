from datetime import datetime, timezone
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Decision(StrEnum):
    ALLOW = "allow"
    DENY = "deny"
    UNKNOWN = "unknown"


class SourceRef(BaseModel):
    connection_id: str
    namespace: str
    external_id: str


class AccessVerdict(BaseModel):
    decision: Decision
    reason: str
    checked_at: datetime = Field(default_factory=utcnow)
    proof_method: str = "development_fixture"


class Evidence(BaseModel):
    evidence_id: str
    document_id: str
    revision_id: str
    chunk_id: str
    grant_id: str
    grant_generation: int
    text: str
    title: str
    locator: str
    source_url: str


class CitationRef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    evidence_id: str


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["answered", "partial", "insufficient_evidence"]
    answer_markdown: str = Field(max_length=16000)
    citations: list[CitationRef] = Field(default_factory=list, max_length=12)
    coverage: Literal["sufficient", "partial", "none"]
    warnings: list[str] = Field(default_factory=list, max_length=10)


class ChatInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=4000)
    model_profile_id: str = "active"
    source_connection_ids: list[str] = Field(default_factory=list, max_length=1)
    client_request_id: UUID


class ConversationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(default="New conversation", min_length=1, max_length=100)
