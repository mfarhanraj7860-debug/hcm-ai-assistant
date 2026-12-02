"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic import AnyHttpUrl, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Settings shared by the agent application."""

    data_mode: Literal["mock", "real"]
    database_url: str
    backend_base_url: AnyHttpUrl
    dashboard_origin: AnyHttpUrl
    policy_max_file_bytes: int = Field(default=10_000_000, gt=0)
    policy_similarity_cutoff: float = Field(default=0.66, ge=-1.0, le=1.0)
    gemini_api_key: SecretStr | None = None
    gemini_embedding_model: str = "gemini-embedding-001"
    gemini_embedding_dimensions: int = Field(default=768, gt=0)
    gemini_embedding_timeout_seconds: float = Field(default=10.0, gt=0)
    gemini_generation_model: str = "gemini-3.5-flash-lite"
    gemini_generation_timeout_seconds: float = Field(default=20.0, gt=0)
    tool_call_limit_per_request: int = Field(default=5, gt=0)
    tool_timeout_seconds: float = Field(default=10.0, gt=0)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return one settings instance for the process."""

    return Settings()
