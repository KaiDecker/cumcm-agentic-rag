"""DeepSeek text adapter using the official OpenAI-compatible chat endpoint."""

from __future__ import annotations

import json
from collections.abc import Callable
from time import perf_counter, sleep
from typing import Any

from pydantic import SecretStr, ValidationError

from cumcm_agent.llm.config import LlmSettings
from cumcm_agent.llm.exceptions import (
    LlmAuthenticationError,
    LlmCapabilityError,
    LlmError,
    LlmInsufficientBalanceError,
    LlmInvalidRequestError,
    LlmRateLimitError,
    LlmResponseError,
    LlmServerError,
    LlmTransportError,
)
from cumcm_agent.llm.retry import parse_retry_after_seconds, retry_delay_seconds
from cumcm_agent.llm.schemas import (
    LlmProviderName,
    LlmRequest,
    LlmResponse,
    LlmResponseFormat,
    LlmUsage,
    ModelCapabilities,
    utc_now,
)
from cumcm_agent.llm.transport import (
    HttpTransportError,
    JsonHttpResponse,
    JsonHttpTransport,
    UrllibJsonHttpTransport,
)

SleepFunction = Callable[[float], None]
ClockFunction = Callable[[], float]


class DeepSeekProvider:
    """Synchronous DeepSeek adapter with bounded retry and normalized output."""

    def __init__(
        self,
        settings: LlmSettings,
        *,
        api_key: SecretStr | str | None = None,
        transport: JsonHttpTransport | None = None,
        sleeper: SleepFunction = sleep,
        clock: ClockFunction = perf_counter,
    ) -> None:
        if settings.provider != "deepseek":
            raise ValueError("DeepSeekProvider requires provider='deepseek'")
        self.settings = settings
        self._api_key = (
            api_key
            if isinstance(api_key, SecretStr)
            else SecretStr(api_key)
            if api_key is not None
            else settings.resolve_api_key()
        )
        self._transport = transport or UrllibJsonHttpTransport()
        self._sleeper = sleeper
        self._clock = clock

    @property
    def name(self) -> LlmProviderName:
        """Return the stable provider name."""

        return LlmProviderName.DEEPSEEK

    @property
    def capabilities(self) -> ModelCapabilities:
        """Declare only capabilities verified for the current DeepSeek API."""

        return ModelCapabilities(
            text_input=True,
            image_input=False,
            json_object_output=True,
            json_schema_output=False,
            tool_calling=False,
            reasoning=False,
        )

    def generate(self, request: LlmRequest) -> LlmResponse:
        """Send one text request and normalize the first assistant choice."""

        model = request.model or self.settings.model
        if request.images:
            raise LlmCapabilityError(
                "DeepSeek configuration does not support image input",
                provider=self.name.value,
                model=model,
            )
        if request.response_format is LlmResponseFormat.JSON_SCHEMA:
            raise LlmCapabilityError(
                "DeepSeek configuration does not support strict JSON Schema output",
                provider=self.name.value,
                model=model,
            )
        if (
            request.response_format is LlmResponseFormat.JSON_OBJECT
            and not self.capabilities.json_object_output
        ):
            raise LlmCapabilityError(
                "DeepSeek configuration does not support JSON-object output",
                provider=self.name.value,
                model=request.model or self.settings.model,
            )

        payload = self._build_payload(request, model=model)
        started_at = self._clock()
        attempt = 0

        while attempt < self.settings.max_attempts:
            attempt += 1
            try:
                response = self._transport.post_json(
                    url=self.settings.chat_completions_url,
                    headers={
                        "Authorization": f"Bearer {self._api_key.get_secret_value()}",
                    },
                    payload=payload,
                    timeout_seconds=self.settings.timeout_seconds,
                )
            except HttpTransportError as exc:
                transport_error = LlmTransportError(
                    "DeepSeek transport failed",
                    provider=self.name.value,
                    model=model,
                    retryable=True,
                )
                if attempt >= self.settings.max_attempts:
                    raise transport_error from exc
                self._sleeper(retry_delay_seconds(self.settings, attempt))
                continue

            if 200 <= response.status_code < 300:
                latency_ms = max(0, round((self._clock() - started_at) * 1000))
                return self._parse_success(
                    response,
                    request=request,
                    requested_model=model,
                    attempt_count=attempt,
                    latency_ms=latency_ms,
                )

            http_error = self._classify_http_error(response, model=model)
            if not http_error.retryable or attempt >= self.settings.max_attempts:
                raise http_error

            retry_after = parse_retry_after_seconds(response.headers)
            delay = (
                retry_after
                if retry_after is not None
                else retry_delay_seconds(self.settings, attempt)
            )
            self._sleeper(min(delay, self.settings.max_retry_delay_seconds))

        raise AssertionError("retry loop terminated unexpectedly")

    @staticmethod
    def _build_payload(request: LlmRequest, *, model: str) -> dict[str, Any]:
        """Translate the portable request into DeepSeek Chat Completions JSON."""

        messages = [
            {"role": message.role.value, "content": message.content} for message in request.messages
        ]
        if request.response_format is LlmResponseFormat.JSON_OBJECT and not any(
            "json" in message.content.lower() for message in request.messages
        ):
            messages.insert(
                0,
                {
                    "role": "system",
                    "content": "Return only one valid JSON object without Markdown fences.",
                },
            )

        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "max_tokens": request.max_output_tokens,
            "stream": False,
            "thinking": {"type": "disabled"},
        }
        if request.temperature is not None:
            payload["temperature"] = request.temperature
        if request.response_format is LlmResponseFormat.JSON_OBJECT:
            payload["response_format"] = {"type": "json_object"}
        return payload

    def _parse_success(
        self,
        response: JsonHttpResponse,
        *,
        request: LlmRequest,
        requested_model: str,
        attempt_count: int,
        latency_ms: int,
    ) -> LlmResponse:
        """Normalize one successful provider response without retaining reasoning text."""

        try:
            payload = response.json()
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise LlmResponseError(
                "DeepSeek returned a non-JSON success response",
                provider=self.name.value,
                model=requested_model,
            ) from exc

        if not isinstance(payload, dict):
            raise LlmResponseError(
                "DeepSeek success response must be a JSON object",
                provider=self.name.value,
                model=requested_model,
            )

        try:
            choices = payload["choices"]
            first_choice = choices[0]
            message = first_choice["message"]
            text = message["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LlmResponseError(
                "DeepSeek response is missing choices[0].message.content",
                provider=self.name.value,
                model=requested_model,
            ) from exc

        if not isinstance(text, str) or not text.strip():
            raise LlmResponseError(
                "DeepSeek returned empty assistant content",
                provider=self.name.value,
                model=requested_model,
            )

        usage_payload = payload.get("usage", {})
        if not isinstance(usage_payload, dict):
            usage_payload = {}
        input_tokens = self._non_negative_int(usage_payload.get("prompt_tokens"))
        output_tokens = self._non_negative_int(usage_payload.get("completion_tokens"))
        provider_total = self._non_negative_int(usage_payload.get("total_tokens"))
        total_tokens = max(provider_total, input_tokens + output_tokens)

        provider_model = payload.get("model")
        normalized_model = provider_model if isinstance(provider_model, str) else requested_model
        provider_request_id = payload.get("id")
        finish_reason = (
            first_choice.get("finish_reason") if isinstance(first_choice, dict) else None
        )

        try:
            return LlmResponse(
                request_id=request.request_id,
                provider=self.name,
                model=normalized_model,
                text=text,
                finish_reason=finish_reason if isinstance(finish_reason, str) else None,
                usage=LlmUsage(
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    total_tokens=total_tokens,
                ),
                provider_request_id=(
                    provider_request_id if isinstance(provider_request_id, str) else None
                ),
                attempt_count=attempt_count,
                latency_ms=latency_ms,
                created_at=utc_now(),
                metadata={
                    "requested_model": requested_model,
                    "response_format": request.response_format.value,
                },
            )
        except ValidationError as exc:
            raise LlmResponseError(
                "DeepSeek response failed normalized schema validation",
                provider=self.name.value,
                model=requested_model,
            ) from exc

    def _classify_http_error(self, response: JsonHttpResponse, *, model: str) -> LlmError:
        """Map official DeepSeek HTTP status classes to typed failures."""

        message = self._safe_error_message(response)
        if response.status_code == 401:
            return LlmAuthenticationError(
                message,
                provider=self.name.value,
                model=model,
                status_code=response.status_code,
                retryable=False,
            )
        if response.status_code == 402:
            return LlmInsufficientBalanceError(
                message,
                provider=self.name.value,
                model=model,
                status_code=response.status_code,
                retryable=False,
            )
        if response.status_code in {400, 404, 409, 422}:
            return LlmInvalidRequestError(
                message,
                provider=self.name.value,
                model=model,
                status_code=response.status_code,
                retryable=False,
            )
        if response.status_code == 429:
            return LlmRateLimitError(
                message,
                provider=self.name.value,
                model=model,
                status_code=response.status_code,
                retryable=True,
            )
        if response.status_code >= 500:
            return LlmServerError(
                message,
                provider=self.name.value,
                model=model,
                status_code=response.status_code,
                retryable=True,
            )
        return LlmResponseError(
            message,
            provider=self.name.value,
            model=model,
            status_code=response.status_code,
            retryable=False,
        )

    @staticmethod
    def _safe_error_message(response: JsonHttpResponse) -> str:
        """Extract a bounded provider error message without echoing request secrets."""

        fallback = f"DeepSeek API returned HTTP {response.status_code}"
        try:
            payload = response.json()
        except (UnicodeDecodeError, json.JSONDecodeError):
            return fallback
        if not isinstance(payload, dict):
            return fallback
        error = payload.get("error")
        if isinstance(error, dict):
            message = error.get("message")
            if isinstance(message, str) and message.strip():
                return message.strip()[:500]
        return fallback

    @staticmethod
    def _non_negative_int(value: object) -> int:
        """Normalize provider token counters while rejecting booleans."""

        if isinstance(value, bool) or not isinstance(value, int):
            return 0
        return max(0, value)
