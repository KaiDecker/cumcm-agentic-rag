"""Safe construction of explicitly configured LLM provider adapters."""

from __future__ import annotations

from cumcm_agent.llm.config import LlmSettings
from cumcm_agent.llm.deepseek import DeepSeekProvider
from cumcm_agent.llm.exceptions import LlmConfigurationError
from cumcm_agent.llm.openai import OpenAIProvider
from cumcm_agent.llm.protocols import LlmProvider
from cumcm_agent.llm.qwen import QwenProvider
from cumcm_agent.llm.third_party_codex import ThirdPartyCodexProvider
from cumcm_agent.llm.transport import JsonHttpTransport


def build_llm_provider(
    settings: LlmSettings | None = None,
    *,
    transport: JsonHttpTransport | None = None,
) -> LlmProvider:
    """Build the selected provider or fail safely while LLM use is disabled."""

    resolved = settings or LlmSettings()
    if resolved.provider == "disabled":
        raise LlmConfigurationError("LLM provider is disabled")
    if resolved.provider == "deepseek":
        return DeepSeekProvider(resolved, transport=transport)
    if resolved.provider == "openai":
        return OpenAIProvider(resolved, transport=transport)
    if resolved.provider == "qwen":
        return QwenProvider(resolved, transport=transport)
    if resolved.provider == "third_party_codex":
        if transport is not None:
            raise LlmConfigurationError(
                "third-party Codex bridge does not use the JSON HTTP transport",
                provider=resolved.provider,
                model=resolved.model,
            )
        return ThirdPartyCodexProvider(resolved)
    raise AssertionError(f"unsupported validated provider: {resolved.provider}")
