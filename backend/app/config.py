from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="WEAVERAG_",
        env_file=".env",
        extra="ignore",
        hide_input_in_errors=True,
    )
    environment: str = "development"
    mock_mode: bool = True
    database_url: str = "sqlite:///./weaverag.db"
    redis_url: str = "redis://localhost:6379/0"
    public_origin: str = "http://localhost:5173"
    encryption_key: str = ""
    google_client_id: str = ""
    google_client_secret: str = ""
    microsoft_client_id: str = ""
    microsoft_client_secret: str = ""
    openai_models: list[str] = ["gpt-4.1-mini", "gpt-4.1"]
    anthropic_models: list[str] = ["claude-sonnet-4-6", "claude-haiku-4-5"]
    session_hours: int = 8

    @model_validator(mode="after")
    def safe_mode(self) -> "Settings":
        if self.environment not in {"development", "test", "production"}:
            raise ValueError("Unknown deployment environment")
        if self.environment == "production":
            if self.mock_mode:
                raise ValueError("Mock mode is forbidden in production")
            raise ValueError(
                "Production serving is gated until OIDC and source permission acceptance pass"
            )
        if self.session_hours < 1 or self.session_hours > 24:
            raise ValueError("Session duration must be 1–24 hours")
        return self
