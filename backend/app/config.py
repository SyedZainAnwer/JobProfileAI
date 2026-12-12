"""Application configuration loaded from environment variables (and an optional .env file)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: str = Field(default="development", alias="APP_ENV")
    secret_key: str = Field(default="", alias="SECRET_KEY")
    database_url: str = Field(
        default="postgresql+psycopg://jobpilot:jobpilot@localhost:5433/jobpilot",
        alias="DATABASE_URL",
    )
    cors_origins: list[str] = Field(default_factory=list, alias="CORS_ORIGINS")
    session_cookie_secure: bool = Field(default=False, alias="SESSION_COOKIE_SECURE")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    # Outbound HTTP used by collectors.
    http_timeout_seconds: float = Field(default=20.0, alias="HTTP_TIMEOUT_SECONDS")
    http_max_retries: int = Field(default=3, alias="HTTP_MAX_RETRIES")
    http_user_agent: str = Field(default="JobPilotAI/0.1 (personal job-search tool)", alias="HTTP_USER_AGENT")

    # Scheduler worker.
    scheduler_tick_seconds: int = Field(default=30, alias="SCHEDULER_TICK_SECONDS")
    scheduler_heartbeat_stale_seconds: int = Field(default=120, alias="SCHEDULER_HEARTBEAT_STALE_SECONDS")

    # Local files (uploaded CVs). Never inside the source tree's tracked folders.
    data_dir: Path = Field(default=REPO_ROOT / "data", alias="DATA_DIR")
    cv_max_bytes: int = Field(default=10 * 1024 * 1024, alias="CV_MAX_BYTES")

    # Matching / AI. Everything runs locally; both providers are optional.
    embeddings_enabled: bool = Field(default=True, alias="EMBEDDINGS_ENABLED")
    embedding_model: str = Field(
        default="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", alias="EMBEDDING_MODEL"
    )
    ollama_url: str = Field(default="http://localhost:11434", alias="OLLAMA_URL")
    ollama_model: str = Field(default="qwen3:4b", alias="OLLAMA_MODEL")
    ollama_timeout_seconds: float = Field(default=180.0, alias="OLLAMA_TIMEOUT_SECONDS")
    # Profile data is sent to Ollama. Only local hosts are allowed unless this is set explicitly.
    ollama_allow_remote: bool = Field(default=False, alias="OLLAMA_ALLOW_REMOTE")
    matching_batch_size: int = Field(default=100, alias="MATCHING_BATCH_SIZE")

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @property
    def is_testing(self) -> bool:
        return self.environment == "testing"


@lru_cache
def get_settings() -> Settings:
    return Settings()
