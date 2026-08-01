"""Typed schemas for private PDF corpus quality audits."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from cumcm_agent.cards.enums import EvidenceLevel
from cumcm_agent.ingestion.schemas import DOCUMENT_ID_PATTERN, SHA256_PATTERN

NonEmptyText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]


def utc_now() -> datetime:
    """Return the current timezone-aware UTC time."""

    return datetime.now(UTC)


class PdfCorpusReadiness(StrEnum):
    """Whether one registered PDF is ready for downstream card generation."""

    READY = "ready"
    REVIEW = "review"
    BLOCKED = "blocked"


class PdfCorpusIssueCode(StrEnum):
    """Stable machine-readable reasons found during a corpus audit."""

    OUTSIDE_TARGET_YEARS = "outside_target_years"
    SOURCE_MISSING = "source_missing"
    SOURCE_HASH_MISMATCH = "source_hash_mismatch"
    SOURCE_SIZE_MISMATCH = "source_size_mismatch"
    EXTRACTION_MISSING = "extraction_missing"
    EXTRACTION_CORRUPTED = "extraction_corrupted"
    EXTRACTION_HASH_MISMATCH = "extraction_hash_mismatch"
    PARTIAL_TEXT = "partial_text"
    IMAGE_ONLY = "image_only"
    METADATA_ONLY = "metadata_only"
    SPARSE_TEXT_PAGES = "sparse_text_pages"
    IMAGE_ONLY_PAGES = "image_only_pages"
    EMPTY_PAGES = "empty_pages"
    ERROR_PAGES = "error_pages"
    EXTRACTION_WARNINGS = "extraction_warnings"
    DUPLICATE_CONTENT = "duplicate_content"


class CorpusAuditModel(BaseModel):
    """Base validation configuration for corpus audit artifacts."""

    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        str_strip_whitespace=True,
    )


class PdfCorpusAuditItem(CorpusAuditModel):
    """Audit result for one registered uploaded PDF."""

    document_id: str = Field(pattern=DOCUMENT_ID_PATTERN)
    publication_year: int = Field(ge=1800, le=2100)
    problem_code: NonEmptyText | None = None
    paper_code: NonEmptyText | None = None
    private_path: NonEmptyText
    registered_file_sha256: str = Field(pattern=SHA256_PATTERN)
    current_file_sha256: str | None = Field(default=None, pattern=SHA256_PATTERN)
    registered_file_size_bytes: int = Field(gt=0)
    current_file_size_bytes: int | None = Field(default=None, ge=0)
    readiness: PdfCorpusReadiness
    evidence_level: EvidenceLevel | None = None
    page_count: int | None = Field(default=None, ge=1)
    total_characters: int | None = Field(default=None, ge=0)
    readable_page_ratio: float | None = Field(default=None, ge=0.0, le=1.0)
    sparse_text_page_count: int | None = Field(default=None, ge=0)
    image_only_page_count: int | None = Field(default=None, ge=0)
    empty_page_count: int | None = Field(default=None, ge=0)
    error_page_count: int | None = Field(default=None, ge=0)
    extraction_warning_count: int | None = Field(default=None, ge=0)
    duplicate_private_paths: list[NonEmptyText] = Field(default_factory=list)
    issue_codes: list[PdfCorpusIssueCode] = Field(default_factory=list)
    notes: list[NonEmptyText] = Field(default_factory=list)

    @field_validator("registered_file_sha256", "current_file_sha256")
    @classmethod
    def normalize_sha256(cls, value: str | None) -> str | None:
        """Normalize hashes to lowercase."""

        return value.lower() if value is not None else None

    @field_validator("issue_codes")
    @classmethod
    def require_unique_issue_codes(
        cls,
        value: list[PdfCorpusIssueCode],
    ) -> list[PdfCorpusIssueCode]:
        """Reject duplicate issue codes while preserving deterministic order."""

        if len(value) != len(set(value)):
            raise ValueError("issue_codes must be unique")
        return value

    @model_validator(mode="after")
    def validate_readiness(self) -> Self:
        """Keep readiness consistent with blocking and review issues."""

        blocking = {
            PdfCorpusIssueCode.SOURCE_MISSING,
            PdfCorpusIssueCode.SOURCE_HASH_MISMATCH,
            PdfCorpusIssueCode.SOURCE_SIZE_MISMATCH,
            PdfCorpusIssueCode.EXTRACTION_MISSING,
            PdfCorpusIssueCode.EXTRACTION_CORRUPTED,
            PdfCorpusIssueCode.EXTRACTION_HASH_MISMATCH,
            PdfCorpusIssueCode.OUTSIDE_TARGET_YEARS,
        }
        if blocking.intersection(self.issue_codes):
            if self.readiness is not PdfCorpusReadiness.BLOCKED:
                raise ValueError("blocking issues require readiness=blocked")
        elif self.issue_codes:
            if self.readiness is not PdfCorpusReadiness.REVIEW:
                raise ValueError("non-blocking issues require readiness=review")
        elif self.readiness is not PdfCorpusReadiness.READY:
            raise ValueError("items without issues require readiness=ready")

        extraction_values = (
            self.evidence_level,
            self.page_count,
            self.total_characters,
            self.readable_page_ratio,
            self.sparse_text_page_count,
            self.image_only_page_count,
            self.empty_page_count,
            self.error_page_count,
            self.extraction_warning_count,
        )
        present_count = sum(value is not None for value in extraction_values)
        if present_count not in {0, len(extraction_values)}:
            raise ValueError("extraction metrics must be either complete or absent")

        return self


class PdfCorpusFileInventoryItem(CorpusAuditModel):
    """One PDF file physically present beneath the private uploads directory."""

    private_path: NonEmptyText
    file_sha256: str = Field(pattern=SHA256_PATTERN)
    file_size_bytes: int = Field(ge=0)
    registered_document_ids: list[str] = Field(default_factory=list)
    duplicate_private_paths: list[NonEmptyText] = Field(default_factory=list)

    @field_validator("file_sha256")
    @classmethod
    def normalize_sha256(cls, value: str) -> str:
        """Normalize inventory hashes to lowercase."""

        return value.lower()

    @field_validator("registered_document_ids")
    @classmethod
    def validate_document_ids(cls, value: list[str]) -> list[str]:
        """Require sorted unique registry identifiers."""

        if value != sorted(set(value)):
            raise ValueError("registered_document_ids must be sorted and unique")
        return value


class PdfCorpusAuditSummary(CorpusAuditModel):
    """Aggregate counts for one corpus audit."""

    uploaded_pdf_count: int = Field(ge=0)
    registered_pdf_count: int = Field(ge=0)
    unregistered_pdf_count: int = Field(ge=0)
    missing_registered_source_count: int = Field(ge=0)
    duplicate_content_group_count: int = Field(ge=0)
    ready_count: int = Field(ge=0)
    review_count: int = Field(ge=0)
    blocked_count: int = Field(ge=0)
    documents_by_year: dict[str, int] = Field(default_factory=dict)
    documents_by_problem_code: dict[str, int] = Field(default_factory=dict)
    documents_by_evidence_level: dict[str, int] = Field(default_factory=dict)
    issues_by_code: dict[str, int] = Field(default_factory=dict)

    @field_validator(
        "documents_by_year",
        "documents_by_problem_code",
        "documents_by_evidence_level",
        "issues_by_code",
    )
    @classmethod
    def validate_count_maps(cls, value: dict[str, int]) -> dict[str, int]:
        """Require deterministic keys and non-negative aggregate values."""

        if any(count < 0 for count in value.values()):
            raise ValueError("aggregate counts cannot be negative")
        return dict(sorted(value.items()))

    @model_validator(mode="after")
    def validate_totals(self) -> Self:
        """Ensure readiness and inventory totals agree."""

        if self.registered_pdf_count != (self.ready_count + self.review_count + self.blocked_count):
            raise ValueError("readiness counts must sum to registered_pdf_count")
        if self.unregistered_pdf_count > self.uploaded_pdf_count:
            raise ValueError("unregistered_pdf_count cannot exceed uploaded_pdf_count")
        if sum(self.documents_by_year.values()) != self.registered_pdf_count:
            raise ValueError("documents_by_year must sum to registered_pdf_count")
        return self


class PdfCorpusAuditReport(CorpusAuditModel):
    """Persistable audit report for the private PDF corpus."""

    schema_version: Literal["1.0"] = "1.0"
    run_id: str = Field(pattern=r"^pdf_audit_[a-z0-9][a-z0-9_-]*$")
    target_year_start: int = Field(ge=1800, le=2100)
    target_year_end: int = Field(ge=1800, le=2100)
    generated_at: datetime = Field(default_factory=utc_now)
    summary: PdfCorpusAuditSummary
    items: list[PdfCorpusAuditItem] = Field(default_factory=list)
    files: list[PdfCorpusFileInventoryItem] = Field(default_factory=list)

    @field_validator("generated_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        """Reject ambiguous naive audit timestamps."""

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("generated_at must include timezone information")
        return value

    @model_validator(mode="after")
    def validate_report_consistency(self) -> Self:
        """Verify ordering and all summary totals against report contents."""

        if self.target_year_end < self.target_year_start:
            raise ValueError("target_year_end cannot be earlier than target_year_start")

        if [item.document_id for item in self.items] != sorted(
            item.document_id for item in self.items
        ):
            raise ValueError("items must be ordered by document_id")
        if [item.private_path for item in self.files] != sorted(
            item.private_path for item in self.files
        ):
            raise ValueError("files must be ordered by private_path")

        if self.summary.registered_pdf_count != len(self.items):
            raise ValueError("registered_pdf_count must equal len(items)")
        if self.summary.uploaded_pdf_count != len(self.files):
            raise ValueError("uploaded_pdf_count must equal len(files)")

        readiness_counts = {
            readiness: sum(item.readiness is readiness for item in self.items)
            for readiness in PdfCorpusReadiness
        }
        if self.summary.ready_count != readiness_counts[PdfCorpusReadiness.READY]:
            raise ValueError("ready_count does not match items")
        if self.summary.review_count != readiness_counts[PdfCorpusReadiness.REVIEW]:
            raise ValueError("review_count does not match items")
        if self.summary.blocked_count != readiness_counts[PdfCorpusReadiness.BLOCKED]:
            raise ValueError("blocked_count does not match items")

        return self
