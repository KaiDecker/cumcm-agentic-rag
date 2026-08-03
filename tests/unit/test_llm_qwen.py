"""Tests for the official Qwen OpenAI-compatible vision adapter."""

from __future__ import annotations

import base64
import json
from collections import deque
from collections.abc import Mapping
from typing import Any

import pytest

from cumcm_agent.llm.config import LlmSettings
from cumcm_agent.llm.exceptions import (
    LlmAuthenticationError,
    LlmCapabilityError,
    LlmRateLimitError,
    LlmTransportError,
)
from cumcm_agent.llm.qwen import QwenProvider
from cumcm_agent.llm.schemas import (
    LlmImageInput,
    LlmJsonSchema,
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
    return JsonHttpResponse(
        status_code=status_code,
        headers=headers,
        body=json.dumps(payload).encode("utf-8"),
    )


def settings(**overrides: object) -> LlmSettings:
    return LlmSettings.qwen_defaults(max_attempts=1, **overrides)


def request(*, response_format: LlmResponseFormat = LlmResponseFormat.JSON_OBJECT) -> LlmRequest:
    return LlmRequest(
        messages=[
            LlmMessage(
                role=LlmMessageRole.USER,
                content="Describe the visible formula and return JSON.",
            )
        ],
        images=[
            LlmImageInput(
                media_type="image/png",
                data_base64=base64.b64encode(b"synthetic-png").decode("ascii"),
            )
        ],
        response_format=response_format,
        json_schema=(
            LlmJsonSchema(
                name="probe",
                schema_definition={
                    "type": "object",
                    "properties": {"formula": {"type": "string"}},
                    "required": ["formula"],
                    "additionalProperties": False,
                },
            )
            if response_format is LlmResponseFormat.JSON_SCHEMA
            else None
        ),
        max_output_tokens=512,
    )


def successful_payload() -> dict[str, object]:
    return {
        "id": "chatcmpl-qwen-test",
        "model": "qwen3.7-flash",
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": '{"formula":"x^2+y^2=1"}',
                },
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": 120,
            "completion_tokens": 20,
            "total_tokens": 140,
        },
    }


def test_qwen_builds_multimodal_json_payload_and_normalizes_success() -> None:
    transport = StubTransport([response(200, successful_payload())])
    provider = QwenProvider(
        settings(),
        api_key="test-secret",
        transport=transport,
        clock=iter([10.0, 10.2]).__next__,
    )

    result = provider.generate(request())

    call = transport.calls[0]
    assert call["url"] == ("https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions")
    assert call["headers"]["Authorization"] == "Bearer test-secret"
    assert call["payload"]["response_format"] == {"type": "json_object"}
    assert call["payload"]["enable_thinking"] is False
    content = call["payload"]["messages"][-1]["content"]
    assert content[0]["type"] == "text"
    assert content[1]["type"] == "image_url"
    assert content[1]["image_url"]["url"].startswith("data:image/png;base64,")
    assert result.provider.value == "qwen"
    assert result.model == "qwen3.7-flash"
    assert result.text == '{"formula":"x^2+y^2=1"}'
    assert result.usage.total_tokens == 140
    assert result.latency_ms == 200


def test_qwen_declares_visual_json_object_capabilities() -> None:
    provider = QwenProvider(settings(), api_key="test-secret", transport=StubTransport([]))

    assert provider.capabilities.image_input is True
    assert provider.capabilities.json_object_output is True
    assert provider.capabilities.json_schema_output is False


def test_qwen_rejects_strict_json_schema_request() -> None:
    provider = QwenProvider(settings(), api_key="test-secret", transport=StubTransport([]))

    with pytest.raises(LlmCapabilityError, match="strict server-side JSON Schema"):
        provider.generate(request(response_format=LlmResponseFormat.JSON_SCHEMA))


def test_qwen_rejects_ocr_model_for_json_artifact_contract() -> None:
    provider = QwenProvider(
        settings(model="qwen-vl-ocr-latest"),
        api_key="test-secret",
        transport=StubTransport([]),
    )

    with pytest.raises(LlmCapabilityError, match="Qwen3-VL"):
        provider.generate(request())


def test_qwen_authentication_failure_is_typed() -> None:
    provider = QwenProvider(
        settings(),
        api_key="bad",
        transport=StubTransport(
            [response(401, {"code": "InvalidApiKey", "message": "invalid key"})]
        ),
    )

    with pytest.raises(LlmAuthenticationError, match="invalid key"):
        provider.generate(request())


def test_qwen_rate_limit_retries_then_raises() -> None:
    provider = QwenProvider(
        LlmSettings.qwen_defaults(max_attempts=2),
        api_key="test-secret",
        transport=StubTransport(
            [
                response(429, {"code": "Throttling", "message": "slow down"}),
                response(429, {"code": "Throttling", "message": "slow down"}),
            ]
        ),
        sleeper=lambda _: None,
    )

    with pytest.raises(LlmRateLimitError):
        provider.generate(request())


def test_qwen_transport_failure_is_typed() -> None:
    provider = QwenProvider(
        settings(),
        api_key="test-secret",
        transport=StubTransport([HttpTransportError("offline")]),
    )

    with pytest.raises(LlmTransportError, match="Qwen transport failed"):
        provider.generate(request())
