"""Tests for the DeepSeek OpenAI-compatible text adapter."""

from __future__ import annotations

import json
from collections import deque
from collections.abc import Mapping
from typing import Any

import pytest

from cumcm_agent.llm.config import LlmSettings
from cumcm_agent.llm.deepseek import DeepSeekProvider
from cumcm_agent.llm.exceptions import (
    LlmAuthenticationError,
    LlmInsufficientBalanceError,
    LlmInvalidRequestError,
    LlmRateLimitError,
    LlmResponseError,
    LlmTransportError,
)
from cumcm_agent.llm.schemas import (
    LlmMessage,
    LlmMessageRole,
    LlmRequest,
    LlmResponseFormat,
)
from cumcm_agent.llm.transport import (
    HttpTransportError,
    JsonHttpResponse,
)


class StubTransport:
    """Return scripted transport responses while retaining safe call details."""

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
        self.calls.append(
            {
                "url": url,
                "headers": dict(headers),
                "payload": dict(payload),
                "timeout_seconds": timeout_seconds,
            }
        )
        result = self.results.popleft()
        if isinstance(result, Exception):
            raise result
        return result


def response(status_code: int, payload: object, **headers: str) -> JsonHttpResponse:
    """Build one compact JSON HTTP response."""

    return JsonHttpResponse(
        status_code=status_code,
        headers=headers,
        body=json.dumps(payload).encode("utf-8"),
    )


def settings(**overrides: object) -> LlmSettings:
    """Build deterministic DeepSeek test settings."""

    values: dict[str, object] = {
        "provider": "deepseek",
        "model": "deepseek-v4-flash",
        "max_attempts": 3,
        "initial_retry_delay_seconds": 0.25,
        "max_retry_delay_seconds": 2,
        "_env_file": None,
    }
    values.update(overrides)
    return LlmSettings(**values)


def request(*, json_output: bool = False) -> LlmRequest:
    """Build one portable user request."""

    return LlmRequest(
        messages=[LlmMessage(role=LlmMessageRole.USER, content="Explain RAG briefly.")],
        response_format=(LlmResponseFormat.JSON_OBJECT if json_output else LlmResponseFormat.TEXT),
        max_output_tokens=300,
    )


def successful_payload() -> dict[str, object]:
    """Return a representative DeepSeek Chat Completions payload."""

    return {
        "id": "chatcmpl-test",
        "model": "deepseek-v4-flash",
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": "RAG combines retrieval with generation.",
                    "reasoning_content": "private reasoning must not be retained",
                },
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": 10,
            "completion_tokens": 6,
            "total_tokens": 16,
        },
    }


def test_provider_builds_chat_payload_and_normalizes_success() -> None:
    transport = StubTransport([response(200, successful_payload())])
    clock_values = iter([10.0, 10.125])
    provider = DeepSeekProvider(
        settings(),
        api_key="test-secret",
        transport=transport,
        clock=lambda: next(clock_values),
    )

    result = provider.generate(request(json_output=True))

    call = transport.calls[0]
    assert call["url"] == "https://api.deepseek.com/chat/completions"
    assert call["headers"]["Authorization"] == "Bearer test-secret"
    assert call["payload"]["response_format"] == {"type": "json_object"}
    assert call["payload"]["max_tokens"] == 300
    assert call["payload"]["thinking"] == {"type": "disabled"}
    assert call["payload"]["messages"][0]["role"] == "system"
    assert "JSON" in call["payload"]["messages"][0]["content"]
    assert result.text == "RAG combines retrieval with generation."
    assert result.usage.total_tokens == 16
    assert result.latency_ms == 125
    assert "reasoning" not in result.metadata
    assert "private reasoning" not in result.model_dump_json()


def test_rate_limit_retries_and_honors_bounded_retry_after() -> None:
    transport = StubTransport(
        [
            response(429, {"error": {"message": "slow down"}}, **{"Retry-After": "10"}),
            response(200, successful_payload()),
        ]
    )
    delays: list[float] = []
    clock_values = iter([1.0, 1.1])
    provider = DeepSeekProvider(
        settings(max_retry_delay_seconds=2),
        api_key="test-secret",
        transport=transport,
        sleeper=delays.append,
        clock=lambda: next(clock_values),
    )

    result = provider.generate(request())

    assert result.attempt_count == 2
    assert delays == [2]
    assert len(transport.calls) == 2


@pytest.mark.parametrize(
    ("status_code", "error_type"),
    [
        (400, LlmInvalidRequestError),
        (401, LlmAuthenticationError),
        (402, LlmInsufficientBalanceError),
        (422, LlmInvalidRequestError),
    ],
)
def test_non_retryable_http_errors_fail_immediately(
    status_code: int,
    error_type: type[Exception],
) -> None:
    transport = StubTransport(
        [response(status_code, {"error": {"message": "provider rejected request"}})]
    )
    provider = DeepSeekProvider(settings(), api_key="test-secret", transport=transport)

    with pytest.raises(error_type, match="provider rejected request"):
        provider.generate(request())

    assert len(transport.calls) == 1


def test_exhausted_rate_limit_is_typed_and_retryable() -> None:
    transport = StubTransport(
        [
            response(429, {"error": {"message": "slow down"}}),
            response(429, {"error": {"message": "slow down"}}),
        ]
    )
    provider = DeepSeekProvider(
        settings(max_attempts=2),
        api_key="test-secret",
        transport=transport,
        sleeper=lambda _: None,
    )

    with pytest.raises(LlmRateLimitError) as exc_info:
        provider.generate(request())

    assert exc_info.value.retryable is True
    assert exc_info.value.status_code == 429


def test_transport_failure_retries_then_raises_typed_error() -> None:
    transport = StubTransport([HttpTransportError("offline"), HttpTransportError("offline")])
    provider = DeepSeekProvider(
        settings(max_attempts=2),
        api_key="test-secret",
        transport=transport,
        sleeper=lambda _: None,
    )

    with pytest.raises(LlmTransportError, match="transport failed") as exc_info:
        provider.generate(request())

    assert exc_info.value.retryable is True
    assert len(transport.calls) == 2


def test_malformed_success_response_raises_response_error() -> None:
    transport = StubTransport([response(200, {"choices": []})])
    provider = DeepSeekProvider(settings(), api_key="test-secret", transport=transport)

    with pytest.raises(LlmResponseError, match="choices"):
        provider.generate(request())
