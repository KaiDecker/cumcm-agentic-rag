"""Provider-neutral schemas for text LLM requests and responses."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Any, Literal, Self
from uuid import UUID, uuid4

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

NonEmptyText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]


def utc_now() -> datetime:
    """Return the current timezone-aware UTC time."""

    return datetime.now(UTC)


class LlmProviderName(StrEnum):
    """Providers implemented by the current text-generation layer."""

    DEEPSEEK = "deepseek"
    FAKE = "fake"


class LlmMessageRole(StrEnum):
    """Supported text-chat message roles."""

    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


class LlmResponseFormat(StrEnum):
    """Portable response formats supported by the abstraction."""

    TEXT = "text"
    JSON_OBJECT = "json_object"


class LlmModel(BaseModel):
    """Base validation configuration for LLM artifacts."""

    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        str_strip_whitespace=True,
    )


class LlmMessage(LlmModel):
    """One provider-neutral text message."""

    role: LlmMessageRole
    content: NonEmptyText


class ModelCapabilities(LlmModel):
    """Explicit model/provider features used for routing and validation."""

    text_input: bool = True
    image_input: bool = False
    json_object_output: bool = False
    json_schema_output: bool = False
    tool_calling: bool = False
    reasoning: bool = False


class LlmUsage(LlmModel):
    """Normalized token accounting returned by a provider."""

    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_total(self) -> Self:
        """Reject totals lower than the visible input and output counts."""

        if self.total_tokens < self.input_tokens + self.output_tokens:
            raise ValueError("total_tokens cannot be lower than input_tokens + output_tokens")
        return self


class LlmRequest(LlmModel):
    """One provider-neutral text-generation request."""

    request_id: UUID = Field(default_factory=uuid4)
    messages: list[LlmMessage] = Field(min_length=1)
    model: NonEmptyText | None = None
    response_format: LlmResponseFormat = LlmResponseFormat.TEXT
    temperature: float | None = Field(default=None, ge=0, le=2)
    max_output_tokens: int = Field(default=1024, ge=1, le=131_072)
    metadata: dict[str, str] = Field(default_factory=dict)

    @field_validator("metadata")
    @classmethod
    def normalize_metadata(cls, value: dict[str, str]) -> dict[str, str]:
        """Require deterministic non-empty metadata keys and values."""

        normalized: dict[str, str] = {}
        for key, item in value.items():
            normalized_key = key.strip()
            normalized_value = item.strip()
            if not normalized_key or not normalized_value:
                raise ValueError("metadata keys and values must be non-empty")
            normalized[normalized_key] = normalized_value
        return dict(sorted(normalized.items()))


class LlmResponse(LlmModel):
    """Normalized text response with auditable provider metadata."""

    schema_version: Literal["1.0"] = "1.0"
    request_id: UUID
    provider: LlmProviderName
    model: NonEmptyText
    text: NonEmptyText
    finish_reason: NonEmptyText | None = None
    usage: LlmUsage = Field(default_factory=LlmUsage)
    provider_request_id: NonEmptyText | None = None
    attempt_count: int = Field(default=1, ge=1)
    latency_ms: int = Field(default=0, ge=0)
    created_at: datetime = Field(default_factory=utc_now)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("created_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        """Reject ambiguous naive response timestamps."""

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("created_at must include timezone information")
        return value
