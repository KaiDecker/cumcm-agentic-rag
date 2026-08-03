"""Deterministic in-memory LLM provider for unit tests and local workflows."""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable
from typing import TypeAlias

from cumcm_agent.llm.exceptions import LlmCapabilityError
from cumcm_agent.llm.schemas import (
    LlmProviderName,
    LlmRequest,
    LlmResponse,
    LlmResponseFormat,
    LlmUsage,
    ModelCapabilities,
    utc_now,
)

FakeResult: TypeAlias = str | LlmResponse | Exception


class FakeProvider:
    """Return scripted results while recording every portable request."""

    def __init__(
        self,
        results: Iterable[FakeResult],
        *,
        model: str = "fake-model",
        capabilities: ModelCapabilities | None = None,
    ) -> None:
        self._results = deque(results)
        self._model = model
        self._capabilities = capabilities or ModelCapabilities(
            text_input=True,
            image_input=False,
            json_object_output=True,
            json_schema_output=False,
        )
        self.requests: list[LlmRequest] = []

    @property
    def name(self) -> LlmProviderName:
        """Return the stable fake-provider identifier."""

        return LlmProviderName.FAKE

    @property
    def capabilities(self) -> ModelCapabilities:
        """Expose explicitly configured deterministic capabilities."""

        return self._capabilities

    def generate(self, request: LlmRequest) -> LlmResponse:
        """Return or raise the next scripted result."""

        if request.images and not self.capabilities.image_input:
            raise LlmCapabilityError(
                "fake provider does not declare image input support",
                provider=self.name.value,
                model=request.model or self._model,
            )
        if (
            request.response_format is LlmResponseFormat.JSON_SCHEMA
            and not self.capabilities.json_schema_output
        ):
            raise LlmCapabilityError(
                "fake provider does not declare JSON Schema output support",
                provider=self.name.value,
                model=request.model or self._model,
            )
        self.requests.append(request)
        if not self._results:
            raise RuntimeError("FakeProvider has no scripted result remaining")
        result = self._results.popleft()
        if isinstance(result, Exception):
            raise result
        if isinstance(result, LlmResponse):
            return result

        return LlmResponse(
            request_id=request.request_id,
            provider=self.name,
            model=request.model or self._model,
            text=result,
            usage=LlmUsage(),
            attempt_count=1,
            latency_ms=0,
            created_at=utc_now(),
        )
