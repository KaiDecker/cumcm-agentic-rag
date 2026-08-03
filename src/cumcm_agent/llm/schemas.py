"""Provider-neutral schemas for text and image LLM requests and responses."""

from __future__ import annotations

import base64
import binascii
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
SHA256_PATTERN = r"^[0-9a-fA-F]{64}$"
JSON_SCHEMA_NAME_PATTERN = r"^[A-Za-z0-9_-]{1,64}$"


def utc_now() -> datetime:
    """Return the current timezone-aware UTC time."""

    return datetime.now(UTC)


class LlmProviderName(StrEnum):
    """Providers implemented by the current generation layer."""

    DEEPSEEK = "deepseek"
    OPENAI = "openai"
    QWEN = "qwen"
    THIRD_PARTY_CODEX = "third_party_codex"
    FAKE = "fake"


class LlmMessageRole(StrEnum):
    """Supported chat message roles."""

    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


class LlmResponseFormat(StrEnum):
    """Portable response formats supported by the abstraction."""

    TEXT = "text"
    JSON_OBJECT = "json_object"
    JSON_SCHEMA = "json_schema"


class LlmImageDetail(StrEnum):
    """Portable image-fidelity hints supported by OpenAI vision models."""

    LOW = "low"
    HIGH = "high"
    ORIGINAL = "original"
    AUTO = "auto"


class LlmImageMediaType(StrEnum):
    """Image media types accepted by the portable request schema."""

    PNG = "image/png"
    JPEG = "image/jpeg"
    WEBP = "image/webp"
    GIF = "image/gif"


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


class LlmImageInput(LlmModel):
    """One inline image input with optional auditable identity metadata."""

    media_type: LlmImageMediaType
    data_base64: NonEmptyText
    detail: LlmImageDetail = LlmImageDetail.HIGH
    image_sha256: str | None = Field(default=None, pattern=SHA256_PATTERN)
    source_name: NonEmptyText | None = None

    @field_validator("data_base64")
    @classmethod
    def validate_base64(cls, value: str) -> str:
        """Require canonical decodable base64 without embedded whitespace."""

        compact = "".join(value.split())
        try:
            decoded = base64.b64decode(compact, validate=True)
        except (ValueError, binascii.Error) as exc:
            raise ValueError("data_base64 must contain valid base64") from exc
        if not decoded:
            raise ValueError("data_base64 must decode to non-empty bytes")
        return compact

    @field_validator("image_sha256")
    @classmethod
    def normalize_sha256(cls, value: str | None) -> str | None:
        """Normalize optional image hashes to lowercase."""

        return value.lower() if value is not None else None

    @property
    def data_url(self) -> str:
        """Return the provider-ready RFC 2397 data URL."""

        return f"data:{self.media_type.value};base64,{self.data_base64}"


class LlmJsonSchema(LlmModel):
    """Strict JSON Schema definition for providers that support it server-side."""

    name: str = Field(pattern=JSON_SCHEMA_NAME_PATTERN)
    schema_definition: dict[str, Any]
    strict: bool = True
    description: NonEmptyText | None = None

    @field_validator("schema_definition")
    @classmethod
    def require_object_schema(cls, value: dict[str, Any]) -> dict[str, Any]:
        """Require a non-empty deterministic JSON-schema object."""

        if not value:
            raise ValueError("schema_definition must be non-empty")
        return value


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
    """One provider-neutral generation request."""

    request_id: UUID = Field(default_factory=uuid4)
    messages: list[LlmMessage] = Field(min_length=1)
    images: list[LlmImageInput] = Field(default_factory=list, max_length=8)
    model: NonEmptyText | None = None
    response_format: LlmResponseFormat = LlmResponseFormat.TEXT
    json_schema: LlmJsonSchema | None = None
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

    @model_validator(mode="after")
    def validate_response_schema(self) -> Self:
        """Keep response-format selection and schema metadata consistent."""

        if self.response_format is LlmResponseFormat.JSON_SCHEMA:
            if self.json_schema is None:
                raise ValueError("json_schema response format requires json_schema")
        elif self.json_schema is not None:
            raise ValueError("json_schema is only valid with json_schema response format")
        return self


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
