"""Tests for safe LLM environment configuration."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from cumcm_agent.llm.config import LlmSettings
from cumcm_agent.llm.exceptions import LlmConfigurationError
from cumcm_agent.llm.factory import build_llm_provider


def test_settings_default_to_disabled() -> None:
    settings = LlmSettings(_env_file=None)

    assert settings.provider == "disabled"
    assert settings.model == "deepseek-v4-flash"
    assert settings.chat_completions_url == "https://api.deepseek.com/chat/completions"


def test_settings_load_llm_prefixed_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CUMCM_LLM_PROVIDER", "deepseek")
    monkeypatch.setenv("CUMCM_LLM_MODEL", "deepseek-v4-pro")
    monkeypatch.setenv("CUMCM_LLM_TIMEOUT_SECONDS", "12.5")

    settings = LlmSettings(_env_file=None)

    assert settings.provider == "deepseek"
    assert settings.model == "deepseek-v4-pro"
    assert settings.timeout_seconds == 12.5


def test_settings_resolve_secret_without_storing_it() -> None:
    settings = LlmSettings(provider="deepseek", _env_file=None)

    secret = settings.resolve_api_key({"DEEPSEEK_API_KEY": " secret-value "})

    assert secret.get_secret_value() == "secret-value"
    assert "secret-value" not in repr(settings)
    assert "secret-value" not in str(settings.model_dump())


def test_settings_resolve_secret_from_project_env_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / ".env").write_text(
        "OPENAI_API_KEY=file-secret\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr("cumcm_agent.llm.config.PROJECT_ROOT", tmp_path)

    settings = LlmSettings.openai_defaults()
    secret = settings.resolve_api_key()

    assert secret.get_secret_value() == "file-secret"
    assert "file-secret" not in repr(settings)
    assert "file-secret" not in str(settings.model_dump())


def test_settings_reject_invalid_api_key_environment_name() -> None:
    with pytest.raises(ValidationError):
        LlmSettings(api_key_env="deepseek-key", _env_file=None)


def test_missing_secret_raises_typed_configuration_error() -> None:
    settings = LlmSettings(provider="deepseek", _env_file=None)

    with pytest.raises(LlmConfigurationError, match="DEEPSEEK_API_KEY"):
        settings.resolve_api_key({})


def test_factory_fails_safely_while_disabled() -> None:
    with pytest.raises(LlmConfigurationError, match="disabled"):
        build_llm_provider(LlmSettings(_env_file=None))


def test_qwen_defaults_use_official_compatible_endpoint() -> None:
    settings = LlmSettings.qwen_defaults()

    assert settings.provider == "qwen"
    assert settings.model == "qwen3.7-flash"
    assert settings.default_max_output_tokens == 8192
    assert settings.api_key_env == "DASHSCOPE_API_KEY"
    assert settings.chat_completions_url == (
        "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
    )
