"""Tests for provider-neutral LLM schemas."""

from __future__ import annotations

from datetime import datetime

import pytest
from pydantic import ValidationError

from cumcm_agent.llm.schemas import (
    LlmMessage,
    LlmMessageRole,
    LlmRequest,
    LlmResponse,
    LlmUsage,
)


def test_request_normalizes_metadata_and_preserves_messages() -> None:
    request = LlmRequest(
        messages=[LlmMessage(role=LlmMessageRole.USER, content=" hello ")],
        metadata={" purpose ": " test "},
    )

    assert request.messages[0].content == "hello"
    assert request.metadata == {"purpose": "test"}


def test_request_rejects_empty_messages() -> None:
    with pytest.raises(ValidationError):
        LlmRequest(messages=[])


def test_usage_rejects_inconsistent_total() -> None:
    with pytest.raises(ValidationError):
        LlmUsage(input_tokens=3, output_tokens=4, total_tokens=6)


def test_response_rejects_naive_timestamp() -> None:
    with pytest.raises(ValidationError):
        LlmResponse(
            request_id=LlmRequest(
                messages=[LlmMessage(role=LlmMessageRole.USER, content="test")]
            ).request_id,
            provider="fake",
            model="fake-model",
            text="response",
            created_at=datetime(2026, 8, 2),
        )
