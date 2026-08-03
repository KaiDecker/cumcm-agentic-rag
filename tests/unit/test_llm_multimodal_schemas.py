"""Tests for portable image input and strict JSON Schema request metadata."""

from __future__ import annotations

import base64

import pytest
from pydantic import ValidationError

from cumcm_agent.llm.schemas import (
    LlmImageDetail,
    LlmImageInput,
    LlmImageMediaType,
    LlmJsonSchema,
    LlmMessage,
    LlmMessageRole,
    LlmRequest,
    LlmResponseFormat,
)


def message() -> LlmMessage:
    return LlmMessage(role=LlmMessageRole.USER, content="Read the page.")


def image() -> LlmImageInput:
    return LlmImageInput(
        media_type=LlmImageMediaType.PNG,
        data_base64=base64.b64encode(b"png-bytes").decode("ascii"),
        detail=LlmImageDetail.HIGH,
        image_sha256="a" * 64,
    )


def test_image_input_builds_data_url_and_normalizes_hash() -> None:
    value = image()
    assert value.data_url.startswith("data:image/png;base64,")
    assert value.image_sha256 == "a" * 64


def test_image_input_rejects_invalid_base64() -> None:
    with pytest.raises(ValidationError, match="valid base64"):
        LlmImageInput(media_type="image/png", data_base64="not%base64")


def test_request_accepts_bounded_images() -> None:
    request = LlmRequest(messages=[message()], images=[image()])
    assert len(request.images) == 1


def test_json_schema_format_requires_schema() -> None:
    with pytest.raises(ValidationError, match="requires json_schema"):
        LlmRequest(messages=[message()], response_format=LlmResponseFormat.JSON_SCHEMA)


def test_schema_is_forbidden_for_other_response_modes() -> None:
    with pytest.raises(ValidationError, match="only valid"):
        LlmRequest(
            messages=[message()],
            json_schema=LlmJsonSchema(
                name="result",
                schema_definition={"type": "object"},
            ),
        )


def test_strict_schema_request_is_valid() -> None:
    request = LlmRequest(
        messages=[message()],
        response_format=LlmResponseFormat.JSON_SCHEMA,
        json_schema=LlmJsonSchema(
            name="page_result",
            schema_definition={"type": "object", "properties": {}},
        ),
    )
    assert request.json_schema is not None
    assert request.json_schema.strict is True


def test_request_rejects_more_than_eight_images() -> None:
    with pytest.raises(ValidationError):
        LlmRequest(messages=[message()], images=[image() for _ in range(9)])
