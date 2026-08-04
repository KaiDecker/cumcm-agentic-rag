"""Typed provenance for promotion-aware paper segmentation inputs."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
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

from cumcm_agent.ingestion.extraction_schemas import PdfPageStatus
from cumcm_agent.ingestion.schemas import DOCUMENT_ID_PATTERN, SHA256_PATTERN
from cumcm_agent.ingestion.visual_adjudication_schemas import EVENT_ID_PATTERN
from cumcm_agent.ingestion.visual_promotion_schemas import PROMOTION_ID_PATTERN
from cumcm_agent.ingestion.visual_review_schemas import utc_now

NonEmptyText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]
SEGMENTATION_INPUT_ID_PATTERN = r"^segmentation_input_[0-9a-f]{64}$"


def sha256_text(value: str) -> str:
    """Hash normalized UTF-8 text."""

    normalized = value.replace("\r\n", "\n").replace("\r", "\n").strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


class SegmentationPageTextSource(StrEnum):
    """Selected source for one page entering segmentation."""

    ORDINARY_EXTRACTION = "ordinary_extraction"
    APPROVED_VISUAL_PROMOTION = "approved_visual_promotion"


class PromotionAwareSegmentationModel(BaseModel):
    """Strict configuration shared by segmentation-input provenance records."""

    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        str_strip_whitespace=True,
    )


class SegmentationPageTextSelection(PromotionAwareSegmentationModel):
    """One deterministic page-text source decision."""

    page_number: int = Field(ge=1)
    source: SegmentationPageTextSource
    original_status: PdfPageStatus
    resolved_status: PdfPageStatus
    character_count: int = Field(ge=0)
    content_sha256: str = Field(pattern=SHA256_PATTERN)
    promotion_id: str | None = Field(default=None, pattern=PROMOTION_ID_PATTERN)
    approval_event_id: str | None = Field(default=None, pattern=EVENT_ID_PATTERN)
    visual_artifact_sha256: str | None = Field(default=None, pattern=SHA256_PATTERN)
    warnings: list[NonEmptyText] = Field(default_factory=list)

    @field_validator("content_sha256", "visual_artifact_sha256")
    @classmethod
    def normalize_sha256(cls, value: str | None) -> str | None:
        """Normalize hexadecimal hashes when present."""

        return value.lower() if value is not None else None

    @model_validator(mode="after")
    def validate_promotion_fields(self) -> Self:
        """Require promotion provenance only for promoted page text."""

        promotion_values = (
            self.promotion_id,
            self.approval_event_id,
            self.visual_artifact_sha256,
        )
        if self.source is SegmentationPageTextSource.APPROVED_VISUAL_PROMOTION:
            if any(value is None for value in promotion_values):
                raise ValueError("promoted page sources require complete promotion provenance")
            if self.resolved_status is not PdfPageStatus.TEXT:
                raise ValueError("promoted page text must resolve to text status")
        elif any(value is not None for value in promotion_values):
            raise ValueError("ordinary extraction sources cannot carry promotion provenance")
        return self


def build_segmentation_input_id(
    *,
    document_id: str,
    extraction_artifact_sha256: str,
    resolved_extraction_sha256: str,
    use_approved_visual_promotions: bool,
    page_sources: Sequence[SegmentationPageTextSelection],
    warnings: Sequence[str],
) -> str:
    """Build a deterministic identity for one resolved segmentation input."""

    payload = {
        "document_id": document_id,
        "extraction_artifact_sha256": extraction_artifact_sha256.lower(),
        "page_sources": [item.model_dump(mode="json") for item in page_sources],
        "resolved_extraction_sha256": resolved_extraction_sha256.lower(),
        "use_approved_visual_promotions": use_approved_visual_promotions,
        "warnings": list(warnings),
    }
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return f"segmentation_input_{hashlib.sha256(canonical).hexdigest()}"


class PromotionAwareSegmentationInputManifest(PromotionAwareSegmentationModel):
    """Persisted page-source manifest for one segmentation run."""

    schema_version: Literal["1.0"] = "1.0"
    manifest_id: str = Field(pattern=SEGMENTATION_INPUT_ID_PATTERN)
    document_id: str = Field(pattern=DOCUMENT_ID_PATTERN)
    source_file_sha256: str = Field(pattern=SHA256_PATTERN)
    extraction_artifact_path: NonEmptyText
    extraction_artifact_sha256: str = Field(pattern=SHA256_PATTERN)
    resolved_extraction_sha256: str = Field(pattern=SHA256_PATTERN)
    use_approved_visual_promotions: bool
    page_count: int = Field(ge=1)
    promoted_page_count: int = Field(ge=0)
    ignored_promotion_count: int = Field(ge=0)
    page_sources: list[SegmentationPageTextSelection] = Field(min_length=1)
    created_at: datetime = Field(default_factory=utc_now)
    warnings: list[NonEmptyText] = Field(default_factory=list)

    @field_validator(
        "source_file_sha256",
        "extraction_artifact_sha256",
        "resolved_extraction_sha256",
    )
    @classmethod
    def normalize_hashes(cls, value: str) -> str:
        """Normalize hexadecimal hashes."""

        return value.lower()

    @field_validator("extraction_artifact_path")
    @classmethod
    def validate_extraction_path(cls, value: str) -> str:
        """Keep the extraction reference under the private extraction root."""

        normalized = value.replace("\\", "/")
        path = PurePosixPath(normalized)
        if (
            path.is_absolute()
            or any(part in {"", ".", ".."} for part in path.parts)
            or path.parts[:2] != ("extracted_text", "pdf")
            or path.suffix != ".json"
        ):
            raise ValueError("extraction_artifact_path must be under extracted_text/pdf/")
        return path.as_posix()

    @field_validator("created_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        """Reject ambiguous naive timestamps."""

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("created_at must include timezone information")
        return value

    @model_validator(mode="after")
    def validate_identity_and_counts(self) -> Self:
        """Verify page ordering, counts, and deterministic identity."""

        page_numbers = [item.page_number for item in self.page_sources]
        if page_numbers != list(range(1, self.page_count + 1)):
            raise ValueError("page_sources must be ordered and numbered from one")
        promoted_count = sum(
            item.source is SegmentationPageTextSource.APPROVED_VISUAL_PROMOTION
            for item in self.page_sources
        )
        if self.promoted_page_count != promoted_count:
            raise ValueError("promoted_page_count does not match page_sources")
        ignored_count = sum(bool(item.warnings) for item in self.page_sources)
        if self.ignored_promotion_count != ignored_count:
            raise ValueError("ignored_promotion_count does not match warned page count")
        expected_id = build_segmentation_input_id(
            document_id=self.document_id,
            extraction_artifact_sha256=self.extraction_artifact_sha256,
            resolved_extraction_sha256=self.resolved_extraction_sha256,
            use_approved_visual_promotions=self.use_approved_visual_promotions,
            page_sources=self.page_sources,
            warnings=self.warnings,
        )
        if self.manifest_id != expected_id:
            raise ValueError("manifest_id does not match resolved page provenance")
        return self
