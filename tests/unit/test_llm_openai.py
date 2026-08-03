"""Tests for the official OpenAI Responses multimodal adapter."""

from __future__ import annotations

import base64
import json
from collections import deque
from collections.abc import Mapping
from typing import Any

import pytest

from cumcm_agent.llm.config import LlmSettings
from cumcm_agent.llm.exceptions import (
    LlmInsufficientBalanceError,
    LlmRateLimitError,
    LlmResponseError,
)
from cumcm_agent.llm.openai import OpenAIProvider
from cumcm_agent.llm.schemas import (
    LlmImageDetail,
    LlmImageInput,
    LlmJsonSchema,
    LlmMessage,
    LlmMessageRole,
    LlmRequest,
    LlmResponseFormat,
)
from cumcm_agent.llm.transport import JsonHttpResponse


class StubTransport:
    def __init__(self, results: list[JsonHttpResponse | Exception]) -> None:
        self.results = deque(results)
        self.calls: list[dict[str, Any]] = []

    def post_json(
        self,
        *,
        url: str,
        headers: Mapping[str, str],
        payload: Mapping[str, Any],
        timeout_seconds: float,
    ) -> JsonHttpResponse:
        self.calls.append({"url": url, "headers": dict(headers), "payload": dict(payload)})
        result = self.results.popleft()
        if isinstance(result, Exception):
            raise result
        return result


def response(status: int, payload: object, **headers: str) -> JsonHttpResponse:
    return JsonHttpResponse(
        status_code=status,
        headers=headers,
        body=json.dumps(payload).encode("utf-8"),
    )


def settings(**overrides: object) -> LlmSettings:
    values: dict[str, object] = {
        "provider": "openai",
        "model": "gpt-5.6-luna",
        "base_url": "https://api.openai.com/v1",
        "api_key_env": "OPENAI_API_KEY",
        "max_attempts": 2,
        "initial_retry_delay_seconds": 0,
        "_env_file": None,
    }
    values.update(overrides)
    return LlmSettings(**values)


def request(*, schema: bool = False, image: bool = False) -> LlmRequest:
    kwargs: dict[str, Any] = {}
    if schema:
        kwargs.update(
            response_format=LlmResponseFormat.JSON_SCHEMA,
            json_schema=LlmJsonSchema(
                name="visual_page",
                schema_definition={
                    "type": "object",
                    "properties": {"summary": {"type": "string"}},
                    "required": ["summary"],
                    "additionalProperties": False,
                },
            ),
        )
    if image:
        kwargs["images"] = [
            LlmImageInput(
                media_type="image/png",
                data_base64=base64.b64encode(b"png").decode("ascii"),
                detail=LlmImageDetail.HIGH,
            )
        ]
    return LlmRequest(
        messages=[LlmMessage(role=LlmMessageRole.USER, content="Analyze this page.")],
        max_output_tokens=500,
        **kwargs,
    )


def success_payload(text: str = '{"summary":"formula page"}') -> dict[str, object]:
    return {
        "id": "resp_test",
        "status": "completed",
        "model": "gpt-5.6-luna",
        "output": [
            {
                "type": "message",
                "content": [{"type": "output_text", "text": text}],
            }
        ],
        "usage": {"input_tokens": 40, "output_tokens": 10, "total_tokens": 50},
    }


def test_openai_builds_multimodal_strict_schema_payload() -> None:
    transport = StubTransport([response(200, success_payload())])
    clock = iter([1.0, 1.125])
    provider = OpenAIProvider(
        settings(), api_key="secret", transport=transport, clock=lambda: next(clock)
    )
    result = provider.generate(request(schema=True, image=True))
    call = transport.calls[0]
    assert call["url"] == "https://api.openai.com/v1/responses"
    assert call["headers"]["Authorization"] == "Bearer secret"
    assert call["payload"]["store"] is False
    assert call["payload"]["max_output_tokens"] == 500
    assert call["payload"]["text"]["format"]["type"] == "json_schema"
    assert call["payload"]["text"]["format"]["strict"] is True
    image_part = call["payload"]["input"][-1]["content"][0]
    assert image_part["type"] == "input_image"
    assert image_part["detail"] == "high"
    assert image_part["image_url"].startswith("data:image/png;base64,")
    assert result.provider.value == "openai"
    assert result.usage.total_tokens == 50
    assert result.latency_ms == 125


def test_openai_uses_direct_output_text_when_available() -> None:
    payload = success_payload()
    payload["output_text"] = "direct text"
    provider = OpenAIProvider(
        settings(), api_key="secret", transport=StubTransport([response(200, payload)])
    )
    assert provider.generate(request()).text == "direct text"


def test_openai_incomplete_response_is_rejected() -> None:
    payload = {
        "id": "resp",
        "status": "incomplete",
        "incomplete_details": {"reason": "max_output_tokens"},
    }
    provider = OpenAIProvider(
        settings(), api_key="secret", transport=StubTransport([response(200, payload)])
    )
    with pytest.raises(LlmResponseError, match="incomplete"):
        provider.generate(request())


def test_openai_refusal_is_rejected() -> None:
    payload = {
        "id": "resp",
        "status": "completed",
        "output": [{"type": "message", "content": [{"type": "refusal", "refusal": "no"}]}],
    }
    provider = OpenAIProvider(
        settings(), api_key="secret", transport=StubTransport([response(200, payload)])
    )
    with pytest.raises(LlmResponseError, match="refused"):
        provider.generate(request())


def test_openai_rate_limit_retries() -> None:
    transport = StubTransport(
        [
            response(429, {"error": {"message": "slow down", "code": "rate_limit"}}),
            response(200, success_payload("ok")),
        ]
    )
    provider = OpenAIProvider(
        settings(), api_key="secret", transport=transport, sleeper=lambda _: None
    )
    assert provider.generate(request()).attempt_count == 2


def test_openai_exhausted_rate_limit_is_typed() -> None:
    transport = StubTransport([response(429, {"error": {"message": "slow", "code": "rate_limit"}})])
    provider = OpenAIProvider(settings(max_attempts=1), api_key="secret", transport=transport)
    with pytest.raises(LlmRateLimitError):
        provider.generate(request())


def test_openai_insufficient_quota_is_not_retried() -> None:
    transport = StubTransport(
        [response(429, {"error": {"message": "insufficient quota", "code": "insufficient_quota"}})]
    )
    provider = OpenAIProvider(settings(), api_key="secret", transport=transport)
    with pytest.raises(LlmInsufficientBalanceError):
        provider.generate(request())
    assert len(transport.calls) == 1


def test_openai_empty_success_is_rejected() -> None:
    provider = OpenAIProvider(
        settings(),
        api_key="secret",
        transport=StubTransport(
            [response(200, {"id": "resp", "status": "completed", "output": []})]
        ),
    )
    with pytest.raises(LlmResponseError, match="missing"):
        provider.generate(request())


def test_openai_settings_helper_uses_official_profile() -> None:
    value = LlmSettings.openai_defaults()
    assert value.provider == "openai"
    assert value.model == "gpt-5.6-luna"
    assert value.responses_url == "https://api.openai.com/v1/responses"
    assert value.api_key_env == "OPENAI_API_KEY"
