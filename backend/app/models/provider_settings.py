from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr


class ProviderInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: Literal["openai", "anthropic"]
    name: str = Field(min_length=1, max_length=100)
    model: str = Field(min_length=1, max_length=100)
    api_key: SecretStr = Field(min_length=8, max_length=1000)


class ProviderView(BaseModel):
    id: str
    provider: str
    name: str
    model: str
    active: bool
    version: int
    status: str = "configured"


@dataclass(frozen=True)
class ProviderSnapshot:
    id: str
    workspace_id: str
    provider: str
    model: str
    version: int
    api_key: str = field(repr=False)
