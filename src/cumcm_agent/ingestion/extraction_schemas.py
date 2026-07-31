"""Typed schemas for page-aware PDF text extraction."""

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


class PdfPageStatus(StrEnum):
    """Extraction result for one PDF page."""

    TEXT = "text"
    SPARSE_TEXT = "sparse_text"
    IMAGE_ONLY = "image_only"
    EMPTY = "empty"
    ERROR = "error"


class ExtractionModel(BaseModel):
    """Base Pydantic configuration for extraction artifacts."""

    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        str_strip_whitespace=True,
    )


class PdfExtractionPolicy(ExtractionModel):
    """Thresholds used to classify pages and document evidence quality."""

    min_text_characters_per_page: int = Field(default=80, ge=1)
    fulltext_min_page_coverage: float = Field(default=0.85, gt=0.0, le=1.0)
    fulltext_min_total_characters: int = Field(default=1000, ge=1)


class PdfPageExtraction(ExtractionModel):
    """Page-aware text and diagnostics for one PDF page."""

    page_number: int = Field(ge=1)
    status: PdfPageStatus
    text: str = ""
    character_count: int = Field(ge=0)
    image_count: int = Field(default=0, ge=0)
    warnings: list[NonEmptyText] = Field(default_factory=list)

    @field_validator("text")
    @classmethod
    def normalize_text(cls, value: str) -> str:
        """Normalize line endings, remove NUL bytes, and trim outer whitespace."""

        return value.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n").strip()

    @model_validator(mode="after")
    def validate_page_consistency(self) -> Self:
        """Keep status and text-derived metrics internally consistent."""

        if self.character_count != len(self.text):
            raise ValueError("character_count must equal len(text)")

        has_text = self.character_count > 0
        text_statuses = {PdfPageStatus.TEXT, PdfPageStatus.SPARSE_TEXT}

        if self.status in text_statuses and not has_text:
            raise ValueError("text page statuses require non-empty text")

        if self.status not in text_statuses and has_text:
            raise ValueError("non-text page statuses require empty text")

        if self.status is PdfPageStatus.IMAGE_ONLY and self.image_count == 0:
            raise ValueError("image_only pages require image_count greater than zero")

        return self


class PdfExtractionMetrics(ExtractionModel):
    """Aggregate extraction metrics used for evidence grading."""

    page_count: int = Field(ge=1)
    text_page_count: int = Field(ge=0)
    sparse_text_page_count: int = Field(ge=0)
    image_only_page_count: int = Field(ge=0)
    empty_page_count: int = Field(ge=0)
    error_page_count: int = Field(ge=0)
    total_characters: int = Field(ge=0)
    readable_page_ratio: float = Field(ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_metric_totals(self) -> Self:
        """Ensure page categories and readable-page ratio agree."""

        classified_pages = (
            self.text_page_count
            + self.sparse_text_page_count
            + self.image_only_page_count
            + self.empty_page_count
            + self.error_page_count
        )
        if classified_pages != self.page_count:
            raise ValueError("page status counts must sum to page_count")

        expected_ratio = (self.text_page_count + self.sparse_text_page_count) / self.page_count
        if abs(self.readable_page_ratio - expected_ratio) > 1e-9:
            raise ValueError("readable_page_ratio is inconsistent with page counts")

        return self


class PdfExtractionResult(ExtractionModel):
    """Persistable result of page-aware text extraction for one PDF."""

    schema_version: Literal["1.0"] = "1.0"
    document_id: str = Field(pattern=DOCUMENT_ID_PATTERN)
    source_file_sha256: str = Field(pattern=SHA256_PATTERN)
    parser_name: Literal["pypdf"] = "pypdf"
    parser_version: NonEmptyText
    evidence_level: EvidenceLevel
    policy: PdfExtractionPolicy
    metrics: PdfExtractionMetrics
    pages: list[PdfPageExtraction] = Field(min_length=1)
    extracted_at: datetime = Field(default_factory=utc_now)
    warnings: list[NonEmptyText] = Field(default_factory=list)

    @field_validator("source_file_sha256")
    @classmethod
    def normalize_sha256(cls, value: str) -> str:
        """Normalize hexadecimal hashes to lowercase."""

        return value.lower()

    @field_validator("extracted_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        """Reject ambiguous naive extraction timestamps."""

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("extracted_at must include timezone information")

        return value

    @model_validator(mode="after")
    def validate_result_consistency(self) -> Self:
        """Verify page numbering and aggregate metrics."""

        expected_numbers = list(range(1, len(self.pages) + 1))
        actual_numbers = [page.page_number for page in self.pages]
        if actual_numbers != expected_numbers:
            raise ValueError("pages must be ordered and numbered from one")

        if self.metrics.page_count != len(self.pages):
            raise ValueError("metrics.page_count must equal len(pages)")

        status_counts = {
            status: sum(page.status is status for page in self.pages) for status in PdfPageStatus
        }
        if self.metrics.text_page_count != status_counts[PdfPageStatus.TEXT]:
            raise ValueError("text_page_count does not match pages")
        if self.metrics.sparse_text_page_count != status_counts[PdfPageStatus.SPARSE_TEXT]:
            raise ValueError("sparse_text_page_count does not match pages")
        if self.metrics.image_only_page_count != status_counts[PdfPageStatus.IMAGE_ONLY]:
            raise ValueError("image_only_page_count does not match pages")
        if self.metrics.empty_page_count != status_counts[PdfPageStatus.EMPTY]:
            raise ValueError("empty_page_count does not match pages")
        if self.metrics.error_page_count != status_counts[PdfPageStatus.ERROR]:
            raise ValueError("error_page_count does not match pages")

        total_characters = sum(page.character_count for page in self.pages)
        if self.metrics.total_characters != total_characters:
            raise ValueError("total_characters does not match pages")

        return self
