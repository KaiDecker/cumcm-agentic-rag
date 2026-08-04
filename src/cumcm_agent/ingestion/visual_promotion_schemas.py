"""Typed schemas for promoting approved visual evidence into canonical page text."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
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

from cumcm_agent.ingestion.extraction_schemas import PdfPageStatus
from cumcm_agent.ingestion.schemas import (
    DOCUMENT_ID_PATTERN,
    SHA256_PATTERN,
    normalize_private_path,
)
from cumcm_agent.ingestion.visual_adjudication_schemas import EVENT_ID_PATTERN
from cumcm_agent.ingestion.visual_enhancement_schemas import (
    VisualConfidence,
    VisualPageKind,
)
from cumcm_agent.ingestion.visual_review_schemas import QUEUE_ITEM_ID_PATTERN, utc_now
from cumcm_agent.llm.schemas import LlmProviderName

NonEmptyText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]
PROMOTION_ID_PATTERN = r"^visual_promotion_[0-9a-f]{64}$"


def sha256_text(value: str) -> str:
    """Hash normalized UTF-8 page text."""

    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def build_visual_promotion_id(
    *,
    queue_item_id: str,
    extraction_artifact_sha256: str,
    visual_artifact_sha256: str,
    approval_event_id: str,
    promoted_markdown_sha256: str,
) -> str:
    """Build a deterministic identity for one approved page promotion."""

    payload = {
        "approval_event_id": approval_event_id,
        "extraction_artifact_sha256": extraction_artifact_sha256.lower(),
        "promoted_markdown_sha256": promoted_markdown_sha256.lower(),
        "queue_item_id": queue_item_id,
        "visual_artifact_sha256": visual_artifact_sha256.lower(),
    }
    canonical = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return f"visual_promotion_{hashlib.sha256(canonical).hexdigest()}"


class VisualPromotionModel(BaseModel):
    """Strict validation shared by private promotion records."""

    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        str_strip_whitespace=True,
    )


class ApprovedVisualPagePromotion(VisualPromotionModel):
    """Canonical page text derived only from a current approved visual artifact."""

    schema_version: Literal["1.0"] = "1.0"
    promotion_id: str = Field(pattern=PROMOTION_ID_PATTERN)
    queue_item_id: str = Field(pattern=QUEUE_ITEM_ID_PATTERN)
    document_id: str = Field(pattern=DOCUMENT_ID_PATTERN)
    page_number: int = Field(ge=1)

    source_private_path: NonEmptyText
    source_file_sha256: str = Field(pattern=SHA256_PATTERN)
    extraction_artifact_path: NonEmptyText
    extraction_artifact_sha256: str = Field(pattern=SHA256_PATTERN)
    original_page_status: PdfPageStatus
    original_text: str

    visual_artifact_path: NonEmptyText
    visual_artifact_sha256: str = Field(pattern=SHA256_PATTERN)
    approval_event_id: str = Field(pattern=EVENT_ID_PATTERN)
    approved_by: NonEmptyText
    approved_at: datetime

    provider: LlmProviderName
    model: NonEmptyText
    prompt_version: NonEmptyText
    page_kind: VisualPageKind
    confidence: VisualConfidence
    promoted_markdown: NonEmptyText
    promoted_markdown_sha256: str = Field(pattern=SHA256_PATTERN)
    visual_summary: NonEmptyText
    warnings: list[NonEmptyText] = Field(default_factory=list)
    promoted_at: datetime = Field(default_factory=utc_now)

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

    @field_validator("visual_artifact_path")
    @classmethod
    def validate_visual_artifact_path(cls, value: str) -> str:
        normalized = value.strip().replace("\\", "/")
        path = PurePosixPath(normalized)
        if (
            path.is_absolute()
            or any(part in {"", ".", ".."} for part in path.parts)
            or path.parts[:2] != ("visual_enhancements", "pdf")
            or path.suffix != ".json"
        ):
            raise ValueError("visual_artifact_path must be under visual_enhancements/pdf/")
        return path.as_posix()

    @field_validator(
        "source_file_sha256",
        "extraction_artifact_sha256",
        "visual_artifact_sha256",
        "promoted_markdown_sha256",
    )
    @classmethod
    def normalize_sha256(cls, value: str) -> str:
        return value.lower()

    @field_validator("approved_at", "promoted_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("promotion timestamps must include timezone information")
        return value

    @field_validator("original_text", "promoted_markdown")
    @classmethod
    def normalize_text(cls, value: str) -> str:
        return value.replace("\r\n", "\n").replace("\r", "\n").strip()

    @model_validator(mode="after")
    def validate_identity(self) -> Self:
        expected_queue_id = f"visual_{self.document_id}_page_{self.page_number:04d}"
        if self.queue_item_id != expected_queue_id:
            raise ValueError("queue_item_id must match document_id and page_number")
        if sha256_text(self.promoted_markdown) != self.promoted_markdown_sha256:
            raise ValueError("promoted_markdown_sha256 does not match promoted text")
        expected_promotion_id = build_visual_promotion_id(
            queue_item_id=self.queue_item_id,
            extraction_artifact_sha256=self.extraction_artifact_sha256,
            visual_artifact_sha256=self.visual_artifact_sha256,
            approval_event_id=self.approval_event_id,
            promoted_markdown_sha256=self.promoted_markdown_sha256,
        )
        if self.promotion_id != expected_promotion_id:
            raise ValueError("promotion_id does not match the canonical provenance")
        return self


class VisualPromotionCandidate(VisualPromotionModel):
    """One currently approved page selected for dry-run or promotion."""

    queue_item_id: str = Field(pattern=QUEUE_ITEM_ID_PATTERN)
    document_id: str = Field(pattern=DOCUMENT_ID_PATTERN)
    page_number: int = Field(ge=1)
    provider: LlmProviderName
    model: NonEmptyText
    visual_artifact_sha256: str = Field(pattern=SHA256_PATTERN)
    approval_event_id: str = Field(pattern=EVENT_ID_PATTERN)
    output_private_path: NonEmptyText

    @field_validator("visual_artifact_sha256")
    @classmethod
    def normalize_sha256(cls, value: str) -> str:
        return value.lower()

    @field_validator("output_private_path")
    @classmethod
    def validate_output_path(cls, value: str) -> str:
        normalized = value.strip().replace("\\", "/")
        path = PurePosixPath(normalized)
        if (
            path.is_absolute()
            or any(part in {"", ".", ".."} for part in path.parts)
            or path.parts[:2] != ("promoted_pages", "pdf")
            or path.suffix != ".json"
        ):
            raise ValueError("output_private_path must be under promoted_pages/pdf/")
        return path.as_posix()


class VisualPromotionRunSummary(VisualPromotionModel):
    """Bounded result of one dry-run or approved-page promotion run."""

    execute: bool
    selected_count: int = Field(ge=0)
    eligible_count: int = Field(ge=0)
    promoted_count: int = Field(ge=0)
    replaced_count: int = Field(ge=0)
    reused_count: int = Field(ge=0)
    failed_count: int = Field(ge=0)
    candidates: list[VisualPromotionCandidate] = Field(default_factory=list)
    failure_messages: list[NonEmptyText] = Field(default_factory=list)
