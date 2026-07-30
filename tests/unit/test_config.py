"""Tests for typed application configuration."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from cumcm_agent.core.config import Settings, clear_settings_cache, get_settings


def test_settings_defaults() -> None:
    settings = Settings(_env_file=None)

    assert settings.app_name == "CUMCM Agentic RAG"
    assert settings.environment == "development"
    assert settings.host == "127.0.0.1"
    assert settings.port == 8000
    assert settings.log_level == "INFO"
    assert settings.log_format == "console"
    assert settings.is_development is True
    assert settings.is_production is False


def test_settings_load_prefixed_environment_variables(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CUMCM_ENVIRONMENT", "production")
    monkeypatch.setenv("CUMCM_DEBUG", "true")
    monkeypatch.setenv("CUMCM_PORT", "9000")
    monkeypatch.setenv("CUMCM_LOG_LEVEL", "warning")
    monkeypatch.setenv("CUMCM_LOG_FORMAT", "json")

    settings = Settings(_env_file=None)

    assert settings.environment == "production"
    assert settings.debug is True
    assert settings.port == 9000
    assert settings.log_level == "WARNING"
    assert settings.log_format == "json"
    assert settings.is_production is True


@pytest.mark.parametrize("port", [0, 65536])
def test_settings_reject_invalid_ports(port: int) -> None:
    with pytest.raises(ValidationError):
        Settings(port=port, _env_file=None)


def test_settings_reject_invalid_log_level() -> None:
    with pytest.raises(ValidationError):
        Settings(log_level="verbose", _env_file=None)


def test_get_settings_is_cached(monkeypatch: pytest.MonkeyPatch) -> None:
    clear_settings_cache()
    monkeypatch.setenv("CUMCM_PORT", "8100")

    first = get_settings()
    second = get_settings()

    assert first is second
    assert first.port == 8100

    clear_settings_cache()
