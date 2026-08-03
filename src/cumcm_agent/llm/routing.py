"""Capability-based routing across configured LLM provider profiles."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from pydantic import AnyHttpUrl, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from cumcm_agent.llm.config import (
    PROJECT_ROOT,
    LlmProviderSetting,
    LlmSettings,
)
from cumcm_agent.llm.exceptions import (
    LlmCapabilityError,
    LlmConfigurationError,
)
from cumcm_agent.llm.factory import build_llm_provider
from cumcm_agent.llm.protocols import LlmProvider
from cumcm_agent.llm.transport import JsonHttpTransport


class LlmCapability(StrEnum):
    """Portable model capabilities that can select different providers."""

    TEXT = "text"
    VISION = "vision"


class LlmProfile(StrEnum):
    """Named, auditable provider combinations supported by the project."""

    DISABLED = "disabled"
    OPENAI = "openai"
    DEEPSEEK_QWEN = "deepseek_qwen"
    QWEN = "qwen"
    THIRD_PARTY_CODEX = "third_party_codex"


class LlmRouteSource(StrEnum):
    """How one concrete provider route was selected."""

    PROFILE = "profile"
    LEGACY = "legacy"
    EXPLICIT = "explicit"


_PROFILE_PROVIDERS: dict[
    LlmProfile,
    dict[LlmCapability, LlmProviderSetting],
] = {
    LlmProfile.OPENAI: {
        LlmCapability.TEXT: "openai",
        LlmCapability.VISION: "openai",
    },
    LlmProfile.DEEPSEEK_QWEN: {
        LlmCapability.TEXT: "deepseek",
        LlmCapability.VISION: "qwen",
    },
    LlmProfile.QWEN: {
        LlmCapability.TEXT: "qwen",
        LlmCapability.VISION: "qwen",
    },
    LlmProfile.THIRD_PARTY_CODEX: {
        LlmCapability.TEXT: "third_party_codex",
        LlmCapability.VISION: "third_party_codex",
    },
}


@dataclass(frozen=True, slots=True)
class ResolvedLlmRoute:
    """One resolved provider configuration for a requested capability."""

    profile: LlmProfile
    capability: LlmCapability
    source: LlmRouteSource
    settings: LlmSettings

    @property
    def endpoint(self) -> str:
        """Return the provider endpoint used by the selected API family."""

        if self.settings.provider == "openai":
            return self.settings.responses_url
        if self.settings.provider == "third_party_codex":
            profile = (
                f" --profile {self.settings.codex_profile}"
                if self.settings.codex_profile is not None
                else ""
            )
            return f"{self.settings.codex_executable} exec{profile}"
        return self.settings.chat_completions_url

    @property
    def profile_label(self) -> str:
        """Return a concise label suitable for logs and dry-run output."""

        if self.source is LlmRouteSource.PROFILE:
            return self.profile.value
        return self.source.value


class LlmRoutingSettings(BaseSettings):
    """Capability-specific routing loaded without resolving API secrets."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        env_prefix="CUMCM_LLM_",
        case_sensitive=False,
        extra="ignore",
    )

    profile: LlmProfile = LlmProfile.DISABLED

    timeout_seconds: float = Field(default=60.0, gt=0, le=600)
    max_attempts: int = Field(default=3, ge=1, le=10)
    initial_retry_delay_seconds: float = Field(default=0.5, ge=0, le=60)
    retry_multiplier: float = Field(default=2.0, ge=1, le=10)
    max_retry_delay_seconds: float = Field(default=8.0, ge=0, le=300)

    text_model: str | None = None
    text_base_url: AnyHttpUrl | None = None
    text_api_key_env: str | None = None
    text_max_output_tokens: int | None = Field(
        default=None,
        ge=1,
        le=131_072,
    )

    vision_model: str | None = None
    vision_base_url: AnyHttpUrl | None = None
    vision_api_key_env: str | None = None
    vision_max_output_tokens: int | None = Field(
        default=None,
        ge=1,
        le=131_072,
    )
    codex_executable: str = "codex"
    codex_profile: str | None = None

    @field_validator("text_model", "vision_model")
    @classmethod
    def normalize_optional_model(cls, value: str | None) -> str | None:
        """Normalize optional capability-specific model overrides."""

        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("model overrides must be non-empty")
        return normalized

    @field_validator("codex_executable")
    @classmethod
    def normalize_codex_executable(cls, value: str) -> str:
        """Normalize the configured Codex CLI executable name or path."""

        normalized = value.strip()
        if not normalized:
            raise ValueError("codex_executable must be non-empty")
        return normalized

    @field_validator("codex_profile")
    @classmethod
    def normalize_optional_codex_profile(cls, value: str | None) -> str | None:
        """Normalize an optional Codex CLI configuration profile."""

        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("codex_profile must be non-empty when configured")
        return normalized

    @field_validator("text_api_key_env", "vision_api_key_env")
    @classmethod
    def validate_optional_api_key_env(cls, value: str | None) -> str | None:
        """Validate optional capability-specific secret variable names."""

        if value is None:
            return None
        normalized = value.strip()
        if (
            not normalized
            or not normalized.replace("_", "").isalnum()
            or normalized.upper() != normalized
        ):
            raise ValueError("API key overrides must be uppercase environment-variable names")
        return normalized

    def resolve(
        self,
        capability: LlmCapability,
        *,
        legacy_settings: LlmSettings | None = None,
        model: str | None = None,
        base_url: str | AnyHttpUrl | None = None,
        api_key_env: str | None = None,
        max_output_tokens: int | None = None,
    ) -> ResolvedLlmRoute:
        """Resolve one capability without reading or retaining an API key."""

        if self.profile is LlmProfile.DISABLED:
            settings = legacy_settings or LlmSettings()
            if settings.provider == "disabled":
                raise LlmConfigurationError("LLM routing profile and legacy provider are disabled")
            source = LlmRouteSource.LEGACY
        else:
            provider = _PROFILE_PROVIDERS[self.profile][capability]
            settings = _provider_defaults(provider)
            source = LlmRouteSource.PROFILE

        overrides: dict[str, object] = {}
        if source is LlmRouteSource.PROFILE:
            overrides.update(
                {
                    "timeout_seconds": self.timeout_seconds,
                    "max_attempts": self.max_attempts,
                    "initial_retry_delay_seconds": (self.initial_retry_delay_seconds),
                    "retry_multiplier": self.retry_multiplier,
                    "max_retry_delay_seconds": self.max_retry_delay_seconds,
                }
            )
        overrides.update(self._capability_overrides(capability))
        if settings.provider == "third_party_codex":
            overrides["codex_executable"] = self.codex_executable
            overrides["codex_profile"] = self.codex_profile
        if model is not None:
            overrides["model"] = model
        if base_url is not None:
            overrides["base_url"] = base_url
        if api_key_env is not None:
            overrides["api_key_env"] = api_key_env
        if max_output_tokens is not None:
            overrides["default_max_output_tokens"] = max_output_tokens

        if overrides:
            settings = LlmSettings.model_validate(
                {
                    **settings.model_dump(mode="python"),
                    **overrides,
                }
            )

        _validate_capability(settings, capability)
        return ResolvedLlmRoute(
            profile=self.profile,
            capability=capability,
            source=source,
            settings=settings,
        )

    def _capability_overrides(self, capability: LlmCapability) -> dict[str, object]:
        prefix = capability.value
        values: dict[str, object] = {}
        for source_name, target_name in (
            (f"{prefix}_model", "model"),
            (f"{prefix}_base_url", "base_url"),
            (f"{prefix}_api_key_env", "api_key_env"),
            (f"{prefix}_max_output_tokens", "default_max_output_tokens"),
        ):
            value = getattr(self, source_name)
            if value is not None:
                values[target_name] = value
        return values


def resolve_llm_route(
    capability: LlmCapability,
    routing_settings: LlmRoutingSettings | None = None,
    *,
    legacy_settings: LlmSettings | None = None,
    model: str | None = None,
    base_url: str | AnyHttpUrl | None = None,
    api_key_env: str | None = None,
    max_output_tokens: int | None = None,
) -> ResolvedLlmRoute:
    """Resolve one named capability to a concrete provider configuration."""

    routing = routing_settings or LlmRoutingSettings()
    return routing.resolve(
        capability,
        legacy_settings=legacy_settings,
        model=model,
        base_url=base_url,
        api_key_env=api_key_env,
        max_output_tokens=max_output_tokens,
    )


def build_routed_llm_provider(
    capability: LlmCapability,
    routing_settings: LlmRoutingSettings | None = None,
    *,
    legacy_settings: LlmSettings | None = None,
    transport: JsonHttpTransport | None = None,
) -> LlmProvider:
    """Construct the provider selected for one capability."""

    route = resolve_llm_route(
        capability,
        routing_settings,
        legacy_settings=legacy_settings,
    )
    provider = build_llm_provider(route.settings, transport=transport)
    if capability is LlmCapability.VISION and not provider.capabilities.image_input:
        raise LlmCapabilityError(
            "resolved vision provider does not support image input",
            provider=provider.name.value,
            model=route.settings.model,
        )
    return provider


def _provider_defaults(provider: LlmProviderSetting) -> LlmSettings:
    if provider == "deepseek":
        return LlmSettings.deepseek_defaults()
    if provider == "openai":
        return LlmSettings.openai_defaults()
    if provider == "qwen":
        return LlmSettings.qwen_defaults()
    if provider == "third_party_codex":
        return LlmSettings.third_party_codex_defaults()
    raise LlmConfigurationError("disabled provider has no runnable defaults")


def _validate_capability(
    settings: LlmSettings,
    capability: LlmCapability,
) -> None:
    if capability is LlmCapability.VISION and settings.provider == "deepseek":
        raise LlmCapabilityError(
            "DeepSeek is configured for text generation and cannot satisfy vision routing",
            provider=settings.provider,
            model=settings.model,
        )
