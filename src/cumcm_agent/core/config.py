"""Typed application configuration."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]

Environment = Literal["development", "test", "production"]
LogFormat = Literal["console", "json"]

_VALID_LOG_LEVELS = {
    "DEBUG",
    "INFO",
    "WARNING",
    "ERROR",
    "CRITICAL",
}


class Settings(BaseSettings):
    """Application settings loaded from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        env_prefix="CUMCM_",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "CUMCM Agentic RAG"
    app_version: str = "0.1.0"
    environment: Environment = "development"
    debug: bool = False

    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)

    log_level: str = "INFO"
    log_format: LogFormat = "console"

    @field_validator("log_level")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        """Normalize and validate the configured log level."""

        normalized = value.strip().upper()

        if normalized not in _VALID_LOG_LEVELS:
            allowed = ", ".join(sorted(_VALID_LOG_LEVELS))
            raise ValueError(f"log_level must be one of: {allowed}")

        return normalized

    @property
    def is_development(self) -> bool:
        """Return whether the application is running in development mode."""

        return self.environment == "development"

    @property
    def is_production(self) -> bool:
        """Return whether the application is running in production mode."""

        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    """Return the cached application settings instance."""

    return Settings()


def clear_settings_cache() -> None:
    """Clear cached settings, primarily for tests and controlled reloads."""

    get_settings.cache_clear()
