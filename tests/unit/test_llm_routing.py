"""Tests for capability-based LLM provider routing."""

from __future__ import annotations

import pytest

from cumcm_agent.llm.config import LlmSettings
from cumcm_agent.llm.deepseek import DeepSeekProvider
from cumcm_agent.llm.exceptions import (
    LlmCapabilityError,
    LlmConfigurationError,
)
from cumcm_agent.llm.routing import (
    LlmCapability,
    LlmProfile,
    LlmRouteSource,
    LlmRoutingSettings,
    build_routed_llm_provider,
    resolve_llm_route,
)


def routing(profile: LlmProfile) -> LlmRoutingSettings:
    return LlmRoutingSettings(profile=profile, _env_file=None)


def test_openai_profile_routes_text_and_vision_to_openai() -> None:
    settings = routing(LlmProfile.OPENAI)

    text = resolve_llm_route(LlmCapability.TEXT, settings)
    vision = resolve_llm_route(LlmCapability.VISION, settings)

    assert text.settings.provider == "openai"
    assert vision.settings.provider == "openai"
    assert text.endpoint == "https://api.openai.com/v1/responses"
    assert vision.endpoint == "https://api.openai.com/v1/responses"


def test_deepseek_qwen_profile_splits_capabilities() -> None:
    settings = routing(LlmProfile.DEEPSEEK_QWEN)

    text = resolve_llm_route(LlmCapability.TEXT, settings)
    vision = resolve_llm_route(LlmCapability.VISION, settings)

    assert text.settings.provider == "deepseek"
    assert text.settings.model == "deepseek-v4-flash"
    assert vision.settings.provider == "qwen"
    assert vision.settings.model == "qwen3.7-flash"


def test_qwen_profile_routes_both_capabilities_to_qwen() -> None:
    settings = routing(LlmProfile.QWEN)

    text = resolve_llm_route(LlmCapability.TEXT, settings)
    vision = resolve_llm_route(LlmCapability.VISION, settings)

    assert text.settings.provider == "qwen"
    assert vision.settings.provider == "qwen"
    assert text.settings.api_key_env == "DASHSCOPE_API_KEY"
    assert vision.settings.default_max_output_tokens == 8192


def test_capability_specific_overrides_do_not_leak_between_routes() -> None:
    settings = LlmRoutingSettings(
        profile=LlmProfile.DEEPSEEK_QWEN,
        text_model="deepseek-custom",
        text_max_output_tokens=2048,
        vision_model="qwen-custom",
        vision_base_url="https://example.com/compatible-mode/v1",
        vision_api_key_env="QWEN_CUSTOM_KEY",
        vision_max_output_tokens=4096,
        _env_file=None,
    )

    text = resolve_llm_route(LlmCapability.TEXT, settings)
    vision = resolve_llm_route(LlmCapability.VISION, settings)

    assert text.settings.model == "deepseek-custom"
    assert text.settings.default_max_output_tokens == 2048
    assert str(text.settings.base_url) == "https://api.deepseek.com/"
    assert vision.settings.model == "qwen-custom"
    assert vision.settings.api_key_env == "QWEN_CUSTOM_KEY"
    assert vision.settings.default_max_output_tokens == 4096
    assert vision.endpoint == "https://example.com/compatible-mode/v1/chat/completions"


def test_disabled_profile_preserves_legacy_qwen_configuration() -> None:
    settings = routing(LlmProfile.DISABLED)
    legacy = LlmSettings.qwen_defaults(model="qwen-legacy")

    route = resolve_llm_route(
        LlmCapability.VISION,
        settings,
        legacy_settings=legacy,
    )

    assert route.source is LlmRouteSource.LEGACY
    assert route.profile_label == "legacy"
    assert route.settings.model == "qwen-legacy"


def test_disabled_profile_preserves_legacy_deepseek_text() -> None:
    route = resolve_llm_route(
        LlmCapability.TEXT,
        routing(LlmProfile.DISABLED),
        legacy_settings=LlmSettings.deepseek_defaults(),
    )

    assert route.settings.provider == "deepseek"
    assert route.source is LlmRouteSource.LEGACY


def test_legacy_deepseek_cannot_satisfy_vision_route() -> None:
    with pytest.raises(LlmCapabilityError, match="cannot satisfy vision"):
        resolve_llm_route(
            LlmCapability.VISION,
            routing(LlmProfile.DISABLED),
            legacy_settings=LlmSettings.deepseek_defaults(),
        )


def test_disabled_profile_without_legacy_provider_fails_safely() -> None:
    with pytest.raises(LlmConfigurationError, match="disabled"):
        resolve_llm_route(
            LlmCapability.TEXT,
            routing(LlmProfile.DISABLED),
            legacy_settings=LlmSettings(_env_file=None),
        )


def test_build_routed_provider_uses_resolved_text_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-secret")

    provider = build_routed_llm_provider(
        LlmCapability.TEXT,
        routing(LlmProfile.DEEPSEEK_QWEN),
    )

    assert isinstance(provider, DeepSeekProvider)


def test_third_party_codex_profile_routes_both_capabilities_to_cli() -> None:
    settings = LlmRoutingSettings(
        profile=LlmProfile.THIRD_PARTY_CODEX,
        codex_executable="codex-custom",
        codex_profile="gateway",
        _env_file=None,
    )

    text_route = resolve_llm_route(LlmCapability.TEXT, settings)
    vision_route = resolve_llm_route(LlmCapability.VISION, settings)

    assert text_route.settings.provider == "third_party_codex"
    assert vision_route.settings.provider == "third_party_codex"
    assert text_route.endpoint == "codex-custom exec --profile gateway"
    assert vision_route.settings.api_key_env == "CODEX_API_KEY"


def test_third_party_codex_profile_accepts_independent_model_overrides() -> None:
    settings = LlmRoutingSettings(
        profile=LlmProfile.THIRD_PARTY_CODEX,
        text_model="text-model",
        vision_model="vision-model",
        _env_file=None,
    )

    assert resolve_llm_route(LlmCapability.TEXT, settings).settings.model == "text-model"
    assert resolve_llm_route(LlmCapability.VISION, settings).settings.model == "vision-model"
