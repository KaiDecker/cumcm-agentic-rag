"""Typed schemas for rendered pages and multimodal-derived evidence."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from pathlib import PurePosixPath
from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from cumcm_agent.ingestion.schemas import (
    DOCUMENT_ID_PATTERN,
    SHA256_PATTERN,
    normalize_private_path,
)
from cumcm_agent.ingestion.visual_review_schemas import QUEUE_ITEM_ID_PATTERN, utc_now
from cumcm_agent.llm.schemas import LlmImageDetail, LlmProviderName, LlmUsage

NonEmptyText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]


class VisualPageKind(StrEnum):
    """Dominant visible information type on one source page."""

    FORMULA = "formula"
    TABLE = "table"
    CODE = "code"
    DIAGRAM = "diagram"
    MIXED = "mixed"
    TEXT = "text"
    UNKNOWN = "unknown"


class VisualConfidence(StrEnum):
    """Conservative confidence label for derived page evidence."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class VisualEnhancementModel(BaseModel):
    """Base validation configuration for private visual evidence."""

    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        str_strip_whitespace=True,
    )


class VisualPageContent(VisualEnhancementModel):
    """Strict model output retained as derived, reviewable evidence."""

    page_kind: VisualPageKind
    transcription_markdown: str
    latex_blocks: list[NonEmptyText]
    table_markdown: list[NonEmptyText]
    code_blocks: list[NonEmptyText]
    visual_summary: NonEmptyText
    warnings: list[NonEmptyText]
    confidence: VisualConfidence
    review_required: bool

    @field_validator("transcription_markdown")
    @classmethod
    def normalize_transcription(cls, value: str) -> str:
        """Normalize line endings without inventing missing text."""

        return value.replace("\r\n", "\n").replace("\r", "\n").strip()

    @field_validator("latex_blocks", "table_markdown", "code_blocks", "warnings")
    @classmethod
    def preserve_stable_unique_values(cls, value: list[str]) -> list[str]:
        """Reject duplicate derived blocks that obscure provenance review."""

        if len(value) != len(set(value)):
            raise ValueError("derived evidence lists must not contain duplicates")
        return value

    @model_validator(mode="after")
    def require_review_for_uncertain_output(self) -> Self:
        """Low confidence or explicit warnings always require review."""

        if self.confidence is VisualConfidence.LOW and not self.review_required:
            raise ValueError("low-confidence output must require review")
        if self.warnings and not self.review_required:
            raise ValueError("output with warnings must require review")
        return self


class RenderedPdfPage(VisualEnhancementModel):
    """Private rendered-page identity used as multimodal request evidence."""

    document_id: str = Field(pattern=DOCUMENT_ID_PATTERN)
    page_number: int = Field(ge=1)
    source_private_path: NonEmptyText
    source_file_sha256: str = Field(pattern=SHA256_PATTERN)
    image_private_path: NonEmptyText
    image_sha256: str = Field(pattern=SHA256_PATTERN)
    media_type: Literal["image/png"] = "image/png"
    width_pixels: int = Field(gt=0)
    height_pixels: int = Field(gt=0)
    dpi: int = Field(ge=72, le=300)

    @field_validator("source_private_path")
    @classmethod
    def validate_source_path(cls, value: str) -> str:
        return normalize_private_path(value)

    @field_validator("image_private_path")
    @classmethod
    def validate_image_path(cls, value: str) -> str:
        normalized = value.strip().replace("\\", "/")
        path = PurePosixPath(normalized)
        if (
            path.is_absolute()
            or any(part in {"", ".", ".."} for part in path.parts)
            or path.parts[:2] != ("rendered_pages", "pdf")
            or path.suffix != ".png"
        ):
            raise ValueError("image_private_path must be under rendered_pages/pdf/")
        return path.as_posix()

    @field_validator("source_file_sha256", "image_sha256")
    @classmethod
    def normalize_sha256(cls, value: str) -> str:
        return value.lower()


class VisualEnhancementArtifact(VisualEnhancementModel):
    """One auditable multimodal result linked to source, render, and request."""

    schema_version: Literal["1.0"] = "1.0"
    queue_item_id: str = Field(pattern=QUEUE_ITEM_ID_PATTERN)
    document_id: str = Field(pattern=DOCUMENT_ID_PATTERN)
    page_number: int = Field(ge=1)
    source_private_path: NonEmptyText
    source_file_sha256: str = Field(pattern=SHA256_PATTERN)
    extraction_artifact_path: NonEmptyText
    extraction_artifact_sha256: str = Field(pattern=SHA256_PATTERN)
    rendered_page: RenderedPdfPage
    provider: LlmProviderName
    model: NonEmptyText
    prompt_version: NonEmptyText
    image_detail: LlmImageDetail
    request_id: str
    provider_request_id: NonEmptyText | None = None
    usage: LlmUsage = Field(default_factory=LlmUsage)
    attempt_count: int = Field(ge=1)
    latency_ms: int = Field(ge=0)
    generated_at: datetime = Field(default_factory=utc_now)
    result: VisualPageContent

    @field_validator("source_private_path")
    @classmethod
    def validate_source_path(cls, value: str) -> str:
        return normalize_private_path(value)

    @field_validator("extraction_artifact_path")
    @classmethod
    def validate_extraction_path(cls, value: str) -> str:
        normalized = value.strip().replace("\\", "/")
        path = PurePosixPath(normalized)
        if (
            path.is_absolute()
            or any(part in {"", ".", ".."} for part in path.parts)
            or path.parts[:2] != ("extracted_text", "pdf")
            or path.suffix != ".json"
        ):
            raise ValueError("extraction_artifact_path must be under extracted_text/pdf/")
        return path.as_posix()

    @field_validator("source_file_sha256", "extraction_artifact_sha256")
    @classmethod
    def normalize_sha256(cls, value: str) -> str:
        return value.lower()

    @field_validator("generated_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("generated_at must include timezone information")
        return value

    @model_validator(mode="after")
    def validate_identity(self) -> Self:
        expected_id = f"visual_{self.document_id}_page_{self.page_number:04d}"
        if self.queue_item_id != expected_id:
            raise ValueError("queue_item_id must match document_id and page_number")
        if self.rendered_page.document_id != self.document_id:
            raise ValueError("rendered page document identity mismatch")
        if self.rendered_page.page_number != self.page_number:
            raise ValueError("rendered page number mismatch")
        if self.rendered_page.source_file_sha256 != self.source_file_sha256:
            raise ValueError("rendered page source hash mismatch")
        return self


class VisualEnhancementRunSummary(VisualEnhancementModel):
    """Counts produced by one selected visual-enhancement run."""

    selected_count: int = Field(ge=0)
    processed_count: int = Field(ge=0)
    reused_count: int = Field(ge=0)
    completed_count: int = Field(ge=0)
    needs_review_count: int = Field(ge=0)
    failed_count: int = Field(ge=0)
    rendered_count: int = Field(ge=0)
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    failure_messages: list[NonEmptyText] = Field(default_factory=list)
