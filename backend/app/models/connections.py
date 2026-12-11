from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ConnectionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    roots: list[str] = Field(min_length=1, max_length=20)

    @field_validator("roots")
    @classmethod
    def root_identifiers(cls, values: list[str]) -> list[str]:
        import re

        if any(not re.fullmatch(r"[A-Za-z0-9_!.:-]{1,200}", v) for v in values):
            raise ValueError("Use source folder IDs rather than URLs")
        return list(dict.fromkeys(values))


class SwitchInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: Literal["google_drive", "sharepoint"]
    organization: str = Field(min_length=1, max_length=200)
    admin_email: str = Field(min_length=3, max_length=320)
    directory_subject: str | None = None

    @model_validator(mode="after")
    def organization_identity(self):
        if self.source == "sharepoint":
            self.organization = str(UUID(self.organization))
            if not self.directory_subject:
                raise ValueError(
                    "The Microsoft administrator directory object ID is required"
                )
            self.directory_subject = str(UUID(self.directory_subject))
        elif (
            "/" in self.organization
            or "@" in self.organization
            or "." not in self.organization
        ):
            raise ValueError("Use a Google Workspace domain")
        self.organization = self.organization.lower()
        if self.admin_email.count("@") != 1 or any(
            c.isspace() for c in self.admin_email
        ):
            raise ValueError("A valid administrator email is required")
        return self


class ConnectionView(BaseModel):
    id: str | None
    source: str
    name: str
    status: str
    roots: list[str]
    generation: int
    identity_connected: bool


class SyncResult(BaseModel):
    indexed: int
    skipped: int
    warnings: list[str]


class SourceDocument(BaseModel):
    external_id: str
    title: str
    text: str
    source_url: str
