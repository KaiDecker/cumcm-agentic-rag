"""Protocols implemented by provider adapters."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from cumcm_agent.llm.schemas import LlmProviderName, LlmRequest, LlmResponse, ModelCapabilities


@runtime_checkable
class LlmProvider(Protocol):
    """Provider-neutral synchronous text-generation interface."""

    @property
    def name(self) -> LlmProviderName:
        """Return the stable provider identifier."""

        ...

    @property
    def capabilities(self) -> ModelCapabilities:
        """Return explicit provider/model capabilities."""

        ...

    def generate(self, request: LlmRequest) -> LlmResponse:
        """Generate one normalized text response."""

        ...
