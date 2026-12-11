from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.api import WorkspaceView


class VerifiedIdentity(BaseModel):
    issuer: str
    subject: str
    email: str
    name: str
    organization: str
    source: str


class InviteInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=320)
    role: Literal["user", "admin"] = "user"
    directory_subject: str | None = Field(default=None, max_length=100)

    @field_validator("email")
    @classmethod
    def email_address(cls, value: str) -> str:
        value = value.strip().lower()
        if value.count("@") != 1 or any(c.isspace() for c in value):
            raise ValueError("Enter a valid email address")
        return value


class InvitationView(BaseModel):
    id: str
    email: str
    role: str
    expires_at: float
    consumed: bool


class InvitationLink(InvitationView):
    link: str


class MemberView(BaseModel):
    id: str
    name: str
    email: str
    role: str
    active: bool


class ProvisionedWorkspace(BaseModel):
    workspace: WorkspaceView
    invitation: InvitationLink
