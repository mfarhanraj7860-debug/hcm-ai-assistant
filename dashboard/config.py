"""Dashboard configuration loaded from the project .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic import AnyHttpUrl, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class DashboardSettings(BaseSettings):
    """Settings used only by the dashboard process."""

    agent_api_url: AnyHttpUrl = "http://127.0.0.1:8000"
    dashboard_session_secret: SecretStr = Field(min_length=24)
    dashboard_cookie_secure: bool = False
    dashboard_request_timeout_seconds: float = Field(default=35.0, gt=0)

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_dashboard_settings() -> DashboardSettings:
    return DashboardSettings()

