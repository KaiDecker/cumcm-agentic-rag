"""Typed schemas for deterministic PDF visual-review queues."""

from __future__ import annotations

from datetime import UTC, datetime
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
from cumcm_agent.ingestion.schemas import (
    DOCUMENT_ID_PATTERN,
    SHA256_PATTERN,
    normalize_private_path,
)

NonEmptyText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]
QUEUE_ITEM_ID_PATTERN = r"^visual_document_[a-z0-9][a-z0-9._-]*_page_[0-9]{4,}$"


def utc_now() -> datetime:
    """Return the current timezone-aware UTC time."""

    return datetime.now(UTC)


class VisualReviewIssueType(StrEnum):
    """Stable reasons that one PDF page may need visual enhancement."""

    SPARSE_TEXT = "sparse_text"
    IMAGE_ONLY = "image_only"
    EMPTY_PAGE = "empty_page"
    EXTRACTION_ERROR = "extraction_error"
    INVALID_UNICODE = "invalid_unicode"


class VisualReviewStatus(StrEnum):
    """Lifecycle status of one visual-review queue item."""

    PENDING = "pending"
    SKIPPED = "skipped"
    COMPLETED = "completed"
    FAILED = "failed"
    NEEDS_REVIEW = "needs_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    CORRECTION_REQUESTED = "correction_requested"
    RESOLVED = "resolved"


class VisualReviewModel(BaseModel):
    """Base validation configuration for visual-review artifacts."""

    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        str_strip_whitespace=True,
    )


class VisualReviewResolution(VisualReviewModel):
    """Why a queue item no longer requires automatic processing."""

    reason: NonEmptyText
    notes: list[NonEmptyText] = Field(default_factory=list)
    resolved_at: datetime = Field(default_factory=utc_now)

    @field_validator("resolved_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        """Reject ambiguous naive resolution timestamps."""

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("resolved_at must include timezone information")
        return value


class VisualReviewQueueItem(VisualReviewModel):
    """One page-level candidate for OCR or multimodal enhancement."""

    schema_version: Literal["1.0"] = "1.0"
    queue_item_id: str = Field(pattern=QUEUE_ITEM_ID_PATTERN)
    document_id: str = Field(pattern=DOCUMENT_ID_PATTERN)
    page_number: int = Field(ge=1)
    publication_year: int = Field(ge=1800, le=2100)
    problem_code: NonEmptyText | None = None
    paper_code: NonEmptyText | None = None
    source_private_path: NonEmptyText
    source_file_sha256: str = Field(pattern=SHA256_PATTERN)
    extraction_artifact_path: NonEmptyText
    extraction_artifact_sha256: str = Field(pattern=SHA256_PATTERN)
    page_status: PdfPageStatus
    issue_types: list[VisualReviewIssueType] = Field(min_length=1)
    page_character_count: int = Field(ge=0)
    image_count: int = Field(ge=0)
    replacement_character_count: int = Field(ge=0)
    page_warnings: list[NonEmptyText] = Field(default_factory=list)
    status: VisualReviewStatus = VisualReviewStatus.PENDING
    resolution: VisualReviewResolution | None = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    @field_validator("source_private_path")
    @classmethod
    def validate_source_private_path(cls, value: str) -> str:
        """Normalize the registered PDF path beneath uploads/."""

        return normalize_private_path(value)

    @field_validator("extraction_artifact_path")
    @classmethod
    def validate_extraction_artifact_path(cls, value: str) -> str:
        """Require a portable path beneath extracted_text/pdf/."""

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
        """Normalize hexadecimal hashes to lowercase."""

        return value.lower()

    @field_validator("issue_types")
    @classmethod
    def require_sorted_unique_issue_types(
        cls,
        value: list[VisualReviewIssueType],
    ) -> list[VisualReviewIssueType]:
        """Require deterministic issue ordering without duplicates."""

        expected = sorted(set(value), key=lambda issue: issue.value)
        if value != expected:
            raise ValueError("issue_types must be sorted and unique")
        return value

    @field_validator("created_at", "updated_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        """Reject ambiguous naive queue timestamps."""

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("queue timestamps must include timezone information")
        return value

    @model_validator(mode="after")
    def validate_consistency(self) -> Self:
        """Keep stable identity, diagnostics, and lifecycle fields consistent."""

        expected_id = f"visual_{self.document_id}_page_{self.page_number:04d}"
        if self.queue_item_id != expected_id:
            raise ValueError("queue_item_id must match document_id and page_number")
        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot be earlier than created_at")

        issue_set = set(self.issue_types)
        expected_status_issue = {
            PdfPageStatus.SPARSE_TEXT: VisualReviewIssueType.SPARSE_TEXT,
            PdfPageStatus.IMAGE_ONLY: VisualReviewIssueType.IMAGE_ONLY,
            PdfPageStatus.EMPTY: VisualReviewIssueType.EMPTY_PAGE,
            PdfPageStatus.ERROR: VisualReviewIssueType.EXTRACTION_ERROR,
        }.get(self.page_status)
        if expected_status_issue is not None and expected_status_issue not in issue_set:
            raise ValueError("page status requires its matching visual-review issue")

        has_invalid_unicode = VisualReviewIssueType.INVALID_UNICODE in issue_set
        if has_invalid_unicode != (self.replacement_character_count > 0):
            raise ValueError("invalid_unicode must agree with replacement_character_count")

        if self.status in {VisualReviewStatus.SKIPPED, VisualReviewStatus.RESOLVED}:
            if self.resolution is None:
                raise ValueError("skipped and resolved items require resolution metadata")
        elif self.resolution is not None:
            raise ValueError("only skipped and resolved items may contain resolution metadata")
        return self


class VisualReviewQueueSummary(VisualReviewModel):
    """Counts produced by one queue-generation run."""

    selected_document_count: int = Field(ge=0)
    active_candidate_count: int = Field(ge=0)
    queue_item_count: int = Field(ge=0)
    added_count: int = Field(ge=0)
    refreshed_count: int = Field(ge=0)
    reused_count: int = Field(ge=0)
    resolved_count: int = Field(ge=0)
    status_counts: dict[str, int] = Field(default_factory=dict)
    issue_counts: dict[str, int] = Field(default_factory=dict)

    @field_validator("status_counts", "issue_counts")
    @classmethod
    def validate_counts(cls, value: dict[str, int]) -> dict[str, int]:
        """Require deterministic, non-negative count maps."""

        if any(count < 0 for count in value.values()):
            raise ValueError("summary counts cannot be negative")
        return dict(sorted(value.items()))
