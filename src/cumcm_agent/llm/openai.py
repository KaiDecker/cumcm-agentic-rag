"""OpenAI Responses adapter for text, image input, and strict structured output."""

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


class OpenAIProvider:
    """Synchronous official OpenAI Responses adapter with bounded retry."""

    def __init__(
        self,
        settings: LlmSettings,
        *,
        api_key: SecretStr | str | None = None,
        transport: JsonHttpTransport | None = None,
        sleeper: SleepFunction = sleep,
        clock: ClockFunction = perf_counter,
    ) -> None:
        if settings.provider != "openai":
            raise ValueError("OpenAIProvider requires provider='openai'")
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

        return LlmProviderName.OPENAI

    @property
    def capabilities(self) -> ModelCapabilities:
        """Declare the Responses capabilities used by this adapter."""

        return ModelCapabilities(
            text_input=True,
            image_input=True,
            json_object_output=True,
            json_schema_output=True,
            tool_calling=False,
            reasoning=False,
        )

    def generate(self, request: LlmRequest) -> LlmResponse:
        """Send one Responses request and normalize final assistant text."""

        model = request.model or self.settings.model
        if request.images and not self.capabilities.image_input:
            raise LlmCapabilityError(
                "OpenAI configuration does not support image input",
                provider=self.name.value,
                model=model,
            )
        if (
            request.response_format is LlmResponseFormat.JSON_SCHEMA
            and not self.capabilities.json_schema_output
        ):
            raise LlmCapabilityError(
                "OpenAI configuration does not support JSON Schema output",
                provider=self.name.value,
                model=model,
            )

        payload = self._build_payload(request, model=model)
        started_at = self._clock()
        attempt = 0
        while attempt < self.settings.max_attempts:
            attempt += 1
            try:
                response = self._transport.post_json(
                    url=self.settings.responses_url,
                    headers={
                        "Authorization": f"Bearer {self._api_key.get_secret_value()}",
                    },
                    payload=payload,
                    timeout_seconds=self.settings.timeout_seconds,
                )
            except HttpTransportError as exc:
                transport_error = LlmTransportError(
                    "OpenAI transport failed",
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
        """Translate a portable request into official Responses JSON."""

        input_items: list[dict[str, Any]] = [
            {"role": message.role.value, "content": message.content} for message in request.messages
        ]
        if request.images:
            image_content: list[dict[str, Any]] = [
                {
                    "type": "input_image",
                    "image_url": image.data_url,
                    "detail": image.detail.value,
                }
                for image in request.images
            ]
            input_items.append({"role": "user", "content": image_content})

        payload: dict[str, Any] = {
            "model": model,
            "input": input_items,
            "max_output_tokens": request.max_output_tokens,
            "store": False,
        }
        if request.temperature is not None:
            payload["temperature"] = request.temperature
        if request.response_format is LlmResponseFormat.JSON_OBJECT:
            payload["text"] = {"format": {"type": "json_object"}}
        elif request.response_format is LlmResponseFormat.JSON_SCHEMA:
            if request.json_schema is None:
                raise AssertionError("validated JSON Schema request has no schema")
            format_payload: dict[str, Any] = {
                "type": "json_schema",
                "name": request.json_schema.name,
                "schema": request.json_schema.schema_definition,
                "strict": request.json_schema.strict,
            }
            if request.json_schema.description is not None:
                format_payload["description"] = request.json_schema.description
            payload["text"] = {"format": format_payload}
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
        """Normalize completed output while refusing hidden reasoning retention."""

        try:
            payload = response.json()
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise LlmResponseError(
                "OpenAI returned a non-JSON success response",
                provider=self.name.value,
                model=requested_model,
            ) from exc
        if not isinstance(payload, dict):
            raise LlmResponseError(
                "OpenAI success response must be a JSON object",
                provider=self.name.value,
                model=requested_model,
            )

        status = payload.get("status")
        if status == "incomplete":
            details = payload.get("incomplete_details")
            reason = details.get("reason") if isinstance(details, dict) else None
            suffix = f": {reason}" if isinstance(reason, str) and reason else ""
            raise LlmResponseError(
                f"OpenAI response was incomplete{suffix}",
                provider=self.name.value,
                model=requested_model,
            )
        text, refusal = self._extract_output(payload)
        if refusal is not None:
            raise LlmResponseError(
                f"OpenAI refused the request: {refusal[:300]}",
                provider=self.name.value,
                model=requested_model,
            )
        if not text:
            raise LlmResponseError(
                "OpenAI response is missing assistant output text",
                provider=self.name.value,
                model=requested_model,
            )

        usage_payload = payload.get("usage", {})
        if not isinstance(usage_payload, dict):
            usage_payload = {}
        input_tokens = self._non_negative_int(usage_payload.get("input_tokens"))
        output_tokens = self._non_negative_int(usage_payload.get("output_tokens"))
        provider_total = self._non_negative_int(usage_payload.get("total_tokens"))
        total_tokens = max(provider_total, input_tokens + output_tokens)
        provider_model = payload.get("model")
        normalized_model = provider_model if isinstance(provider_model, str) else requested_model
        provider_request_id = payload.get("id")

        try:
            return LlmResponse(
                request_id=request.request_id,
                provider=self.name,
                model=normalized_model,
                text=text,
                finish_reason=status if isinstance(status, str) else "completed",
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
                    "image_count": len(request.images),
                    "status": status if isinstance(status, str) else "completed",
                },
            )
        except ValidationError as exc:
            raise LlmResponseError(
                "OpenAI response failed normalized schema validation",
                provider=self.name.value,
                model=requested_model,
            ) from exc

    @staticmethod
    def _extract_output(payload: dict[str, Any]) -> tuple[str, str | None]:
        direct = payload.get("output_text")
        if isinstance(direct, str) and direct.strip():
            return direct.strip(), None

        texts: list[str] = []
        refusals: list[str] = []
        output = payload.get("output", [])
        if not isinstance(output, list):
            return "", None
        for item in output:
            if not isinstance(item, dict) or item.get("type") != "message":
                continue
            content = item.get("content", [])
            if not isinstance(content, list):
                continue
            for part in content:
                if not isinstance(part, dict):
                    continue
                part_type = part.get("type")
                if part_type == "output_text":
                    value = part.get("text")
                    if isinstance(value, str) and value.strip():
                        texts.append(value.strip())
                elif part_type == "refusal":
                    value = part.get("refusal")
                    if isinstance(value, str) and value.strip():
                        refusals.append(value.strip())
        return "\n".join(texts), "\n".join(refusals) or None

    def _classify_http_error(self, response: JsonHttpResponse, *, model: str) -> LlmError:
        message, code = self._safe_error(response)
        if response.status_code == 401:
            return LlmAuthenticationError(
                message,
                provider=self.name.value,
                model=model,
                status_code=response.status_code,
                retryable=False,
            )
        if response.status_code == 429 and (
            code == "insufficient_quota" or "quota" in message.casefold()
        ):
            return LlmInsufficientBalanceError(
                message,
                provider=self.name.value,
                model=model,
                status_code=response.status_code,
                retryable=False,
            )
        if response.status_code in {400, 403, 404, 409, 422}:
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
    def _safe_error(response: JsonHttpResponse) -> tuple[str, str | None]:
        fallback = f"OpenAI API returned HTTP {response.status_code}"
        try:
            payload = response.json()
        except (UnicodeDecodeError, json.JSONDecodeError):
            return fallback, None
        if not isinstance(payload, dict):
            return fallback, None
        error = payload.get("error")
        if not isinstance(error, dict):
            return fallback, None
        message = error.get("message")
        code = error.get("code")
        normalized_message = message.strip()[:500] if isinstance(message, str) else fallback
        return normalized_message, code if isinstance(code, str) else None

    @staticmethod
    def _non_negative_int(value: object) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            return 0
        return max(0, value)
