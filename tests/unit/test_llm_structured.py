"""Tests for fake providers and client-side structured-output validation."""

from __future__ import annotations

import pytest
from pydantic import BaseModel, ConfigDict

from cumcm_agent.llm.exceptions import LlmStructuredOutputError
from cumcm_agent.llm.fake import FakeProvider
from cumcm_agent.llm.schemas import (
    LlmMessage,
    LlmMessageRole,
    LlmRequest,
    LlmResponseFormat,
)
from cumcm_agent.llm.structured import generate_structured


class Decision(BaseModel):
    """Small structured response used by tests."""

    model_config = ConfigDict(extra="forbid")

    method: str
    confidence: float


def request() -> LlmRequest:
    """Build one ordinary provider-neutral request."""

    return LlmRequest(messages=[LlmMessage(role=LlmMessageRole.USER, content="Choose a method.")])


def test_fake_provider_records_requests_and_validates_structured_json() -> None:
    provider = FakeProvider(['{"method":"linear programming","confidence":0.8}'])

    result = generate_structured(provider, request(), Decision)

    assert result.data.method == "linear programming"
    assert result.data.confidence == 0.8
    assert len(provider.requests) == 1
    sent = provider.requests[0]
    assert sent.response_format is LlmResponseFormat.JSON_OBJECT
    assert sent.messages[0].role is LlmMessageRole.SYSTEM
    assert "JSON Schema" in sent.messages[0].content


def test_structured_output_rejects_invalid_json() -> None:
    provider = FakeProvider(["not json"])

    with pytest.raises(LlmStructuredOutputError, match="invalid JSON"):
        generate_structured(provider, request(), Decision)


def test_structured_output_rejects_schema_mismatch() -> None:
    provider = FakeProvider(['{"method":"linear programming"}'])

    with pytest.raises(LlmStructuredOutputError, match="response schema"):
        generate_structured(provider, request(), Decision)


def test_fake_provider_raises_scripted_exception() -> None:
    provider = FakeProvider([RuntimeError("scripted")])

    with pytest.raises(RuntimeError, match="scripted"):
        provider.generate(request())
