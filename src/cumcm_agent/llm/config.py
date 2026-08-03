"""Typed LLM provider configuration loaded without storing API secrets."""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Literal, Self

from dotenv import dotenv_values
from pydantic import AnyHttpUrl, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from cumcm_agent.llm.exceptions import LlmConfigurationError

PROJECT_ROOT = Path(__file__).resolve().parents[3]
LlmProviderSetting = Literal[
    "disabled",
    "deepseek",
    "openai",
    "qwen",
    "third_party_codex",
]


class LlmSettings(BaseSettings):
    """Settings for one explicitly selected LLM provider profile."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        env_prefix="CUMCM_LLM_",
        case_sensitive=False,
        extra="ignore",
    )

    provider: LlmProviderSetting = "disabled"
    model: str = "deepseek-v4-flash"
    base_url: AnyHttpUrl = AnyHttpUrl("https://api.deepseek.com")
    api_key_env: str = "DEEPSEEK_API_KEY"
    timeout_seconds: float = Field(default=60.0, gt=0, le=600)
    max_attempts: int = Field(default=3, ge=1, le=10)
    initial_retry_delay_seconds: float = Field(default=0.5, ge=0, le=60)
    retry_multiplier: float = Field(default=2.0, ge=1, le=10)
    max_retry_delay_seconds: float = Field(default=8.0, ge=0, le=300)
    default_max_output_tokens: int = Field(default=1024, ge=1, le=131_072)
    codex_executable: str = "codex"
    codex_profile: str | None = None

    @field_validator("model", "api_key_env", "codex_executable")
    @classmethod
    def require_non_empty(cls, value: str) -> str:
        """Normalize required model and environment-variable names."""

        normalized = value.strip()
        if not normalized:
            raise ValueError("value must be non-empty")
        return normalized

    @field_validator("codex_profile")
    @classmethod
    def normalize_optional_codex_profile(cls, value: str | None) -> str | None:
        """Normalize an optional Codex CLI config-profile name."""

        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("codex_profile must be non-empty when configured")
        return normalized

    @field_validator("api_key_env")
    @classmethod
    def validate_api_key_env(cls, value: str) -> str:
        """Require a portable uppercase environment-variable identifier."""

        if not value.replace("_", "").isalnum() or value.upper() != value:
            raise ValueError("api_key_env must be an uppercase environment-variable name")
        return value

    @classmethod
    def deepseek_defaults(
        cls,
        *,
        model: str = "deepseek-v4-flash",
        **overrides: object,
    ) -> Self:
        """Build official DeepSeek text defaults without resolving a secret."""

        values: dict[str, object] = {
            "provider": "deepseek",
            "model": model,
            "base_url": "https://api.deepseek.com",
            "api_key_env": "DEEPSEEK_API_KEY",
            "default_max_output_tokens": 1024,
            "_env_file": None,
        }
        values.update(overrides)
        return cls.model_validate(values)

    @classmethod
    def openai_defaults(
        cls,
        *,
        model: str = "gpt-5.6-luna",
        **overrides: object,
    ) -> Self:
        """Build safe official-OpenAI defaults without resolving a secret."""

        values: dict[str, object] = {
            "provider": "openai",
            "model": model,
            "base_url": "https://api.openai.com/v1",
            "api_key_env": "OPENAI_API_KEY",
            "default_max_output_tokens": 2048,
            "_env_file": None,
        }
        values.update(overrides)
        return cls.model_validate(values)

    @classmethod
    def qwen_defaults(
        cls,
        *,
        model: str = "qwen3.7-flash",
        **overrides: object,
    ) -> Self:
        """Build official Qwen vision defaults without resolving a secret."""

        values: dict[str, object] = {
            "provider": "qwen",
            "model": model,
            "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "api_key_env": "DASHSCOPE_API_KEY",
            "default_max_output_tokens": 8192,
            "_env_file": None,
        }
        values.update(overrides)
        return cls.model_validate(values)

    @classmethod
    def third_party_codex_defaults(
        cls,
        *,
        model: str = "gpt-5.6-sol",
        **overrides: object,
    ) -> Self:
        """Build generic third-party Codex CLI bridge defaults."""

        values: dict[str, object] = {
            "provider": "third_party_codex",
            "model": model,
            "base_url": "https://codex-cli.invalid",
            "api_key_env": "CODEX_API_KEY",
            "default_max_output_tokens": 8192,
            "codex_executable": "codex",
            "codex_profile": None,
            "_env_file": None,
        }
        values.update(overrides)
        return cls.model_validate(values)

    @property
    def normalized_base_url(self) -> str:
        """Return the provider base URL without a trailing slash."""

        return str(self.base_url).rstrip("/")

    @property
    def chat_completions_url(self) -> str:
        """Return the OpenAI-compatible Chat Completions endpoint."""

        return f"{self.normalized_base_url}/chat/completions"

    @property
    def responses_url(self) -> str:
        """Return the OpenAI Responses endpoint."""

        return f"{self.normalized_base_url}/responses"

    def resolve_api_key(
        self,
        environ: Mapping[str, str] | None = None,
    ) -> SecretStr:
        """Resolve the configured secret at call time without retaining it in settings."""

        source = os.environ if environ is None else environ
        value = source.get(self.api_key_env, "").strip()
        if not value and environ is None:
            env_values = dotenv_values(PROJECT_ROOT / ".env")
            env_file_value = env_values.get(self.api_key_env)
            if isinstance(env_file_value, str):
                value = env_file_value.strip()
        if not value:
            raise LlmConfigurationError(
                f"required API key environment variable is not set: {self.api_key_env}",
                provider=self.provider,
                model=self.model,
            )
        return SecretStr(value)
