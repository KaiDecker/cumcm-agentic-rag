"""Typed schemas for deterministic paper structure segmentation."""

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

from cumcm_agent.ingestion.schemas import DOCUMENT_ID_PATTERN, SHA256_PATTERN

NonEmptyText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]

CHUNK_ID_PATTERN = r"^chunk_[a-z0-9][a-z0-9._-]*_[0-9]{4}$"
SECTION_ID_PATTERN = r"^section_[a-z0-9][a-z0-9._-]*_[0-9]{4}$"


def utc_now() -> datetime:
    """Return the current timezone-aware UTC time."""

    return datetime.now(UTC)


class PaperSectionType(StrEnum):
    """Canonical section categories useful for mathematical-modeling retrieval."""

    TITLE = "title"
    ABSTRACT = "abstract"
    KEYWORDS = "keywords"
    INTRODUCTION = "introduction"
    PROBLEM_RESTATEMENT = "problem_restatement"
    PROBLEM_ANALYSIS = "problem_analysis"
    ASSUMPTIONS = "assumptions"
    SYMBOLS = "symbols"
    DATA_PREPROCESSING = "data_preprocessing"
    MODEL_ESTABLISHMENT = "model_establishment"
    MODEL_SOLUTION = "model_solution"
    RESULTS_ANALYSIS = "results_analysis"
    MODEL_VALIDATION = "model_validation"
    SENSITIVITY_ANALYSIS = "sensitivity_analysis"
    MODEL_EVALUATION = "model_evaluation"
    CONCLUSIONS = "conclusions"
    REFERENCES = "references"
    APPENDIX = "appendix"
    OTHER = "other"


class SectionClassificationMethod(StrEnum):
    """How a canonical section type was assigned."""

    RULE = "rule"
    INHERITED = "inherited"
    FALLBACK = "fallback"


class SegmentationModel(BaseModel):
    """Base Pydantic configuration for segmentation artifacts."""

    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        str_strip_whitespace=True,
    )


class PaperSegmentationPolicy(SegmentationModel):
    """Deterministic thresholds for heading detection, cleanup, and chunking."""

    max_chunk_characters: int = Field(default=1800, ge=200)
    min_chunk_characters: int = Field(default=300, ge=1)
    overlap_characters: int = Field(default=180, ge=0)
    max_heading_characters: int = Field(default=60, ge=4)
    repeated_margin_line_count: int = Field(default=3, ge=1, le=10)
    repeated_margin_min_pages: int = Field(default=3, ge=2)
    repeated_margin_min_ratio: float = Field(default=0.5, gt=0.0, le=1.0)
    repeated_margin_max_characters: int = Field(default=80, ge=1)
    include_sparse_text_pages: bool = True

    @model_validator(mode="after")
    def validate_chunk_thresholds(self) -> Self:
        """Require a usable ordering between minimum, maximum, and overlap."""

        if self.min_chunk_characters > self.max_chunk_characters:
            raise ValueError("min_chunk_characters cannot exceed max_chunk_characters")
        if self.overlap_characters >= self.max_chunk_characters:
            raise ValueError("overlap_characters must be smaller than max_chunk_characters")
        return self


class PaperTextFragment(SegmentationModel):
    """A page-scoped text fragment retained inside one evidence chunk."""

    page_number: int = Field(ge=1)
    text: NonEmptyText
    character_count: int = Field(ge=1)

    @model_validator(mode="after")
    def validate_character_count(self) -> Self:
        """Keep fragment metrics consistent with normalized text."""

        if self.character_count != len(self.text):
            raise ValueError("character_count must equal len(text)")
        return self


class PaperEvidenceChunk(SegmentationModel):
    """A retrieval-ready, page-aware chunk from one structural section."""

    chunk_id: str = Field(pattern=CHUNK_ID_PATTERN)
    document_id: str = Field(pattern=DOCUMENT_ID_PATTERN)
    sequence: int = Field(ge=1)
    section_id: str = Field(pattern=SECTION_ID_PATTERN)
    section_type: PaperSectionType
    section_title: NonEmptyText
    heading_level: int = Field(ge=0, le=9)
    page_start: int = Field(ge=1)
    page_end: int = Field(ge=1)
    page_numbers: list[int] = Field(min_length=1)
    fragments: list[PaperTextFragment] = Field(min_length=1)
    text: NonEmptyText
    character_count: int = Field(ge=1)
    content_sha256: str = Field(pattern=SHA256_PATTERN)
    overlap_from_previous: bool = False
    warnings: list[NonEmptyText] = Field(default_factory=list)

    @field_validator("content_sha256")
    @classmethod
    def normalize_sha256(cls, value: str) -> str:
        """Normalize hexadecimal hashes to lowercase."""

        return value.lower()

    @model_validator(mode="after")
    def validate_chunk_consistency(self) -> Self:
        """Verify text, pages, and aggregate metrics agree with fragments."""

        expected_text = "\n".join(fragment.text for fragment in self.fragments)
        if self.text != expected_text:
            raise ValueError("text must equal newline-joined fragment text")
        if self.character_count != len(self.text):
            raise ValueError("character_count must equal len(text)")

        expected_pages = list(dict.fromkeys(fragment.page_number for fragment in self.fragments))
        if self.page_numbers != expected_pages:
            raise ValueError("page_numbers must match fragment page order")
        if self.page_start != min(expected_pages) or self.page_end != max(expected_pages):
            raise ValueError("page_start and page_end must match fragment pages")
        if self.page_start > self.page_end:
            raise ValueError("page_start cannot exceed page_end")
        return self


class PaperSection(SegmentationModel):
    """One detected structural section and its retrieval chunk references."""

    section_id: str = Field(pattern=SECTION_ID_PATTERN)
    sequence: int = Field(ge=1)
    section_type: PaperSectionType
    title: NonEmptyText
    heading_level: int = Field(ge=0, le=9)
    classification_method: SectionClassificationMethod
    page_start: int = Field(ge=1)
    page_end: int = Field(ge=1)
    chunk_ids: list[str] = Field(min_length=1)
    character_count: int = Field(ge=1)
    warnings: list[NonEmptyText] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_page_range(self) -> Self:
        """Require an ordered section page range."""

        if self.page_start > self.page_end:
            raise ValueError("page_start cannot exceed page_end")
        return self


class PaperSegmentationMetrics(SegmentationModel):
    """Aggregate diagnostics for one segmentation artifact."""

    source_page_count: int = Field(ge=1)
    readable_page_count: int = Field(ge=1)
    omitted_line_count: int = Field(ge=0)
    repeated_margin_line_count: int = Field(ge=0)
    detected_heading_count: int = Field(ge=0)
    section_count: int = Field(ge=1)
    chunk_count: int = Field(ge=1)
    source_character_count: int = Field(ge=1)
    normalized_character_count: int = Field(ge=1)
    chunk_character_count: int = Field(ge=1)


class PaperSegmentationResult(SegmentationModel):
    """Persistable structural sections and page-aware retrieval chunks."""

    schema_version: Literal["1.0"] = "1.0"
    document_id: str = Field(pattern=DOCUMENT_ID_PATTERN)
    source_file_sha256: str = Field(pattern=SHA256_PATTERN)
    source_extraction_sha256: str = Field(pattern=SHA256_PATTERN)
    segmenter_name: Literal["deterministic-paper-segmenter"] = "deterministic-paper-segmenter"
    segmenter_version: Literal["1.0"] = "1.0"
    policy: PaperSegmentationPolicy
    metrics: PaperSegmentationMetrics
    sections: list[PaperSection] = Field(min_length=1)
    chunks: list[PaperEvidenceChunk] = Field(min_length=1)
    segmented_at: datetime = Field(default_factory=utc_now)
    warnings: list[NonEmptyText] = Field(default_factory=list)

    @field_validator("source_file_sha256", "source_extraction_sha256")
    @classmethod
    def normalize_hashes(cls, value: str) -> str:
        """Normalize hexadecimal hashes to lowercase."""

        return value.lower()

    @field_validator("segmented_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        """Reject ambiguous naive timestamps."""

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("segmented_at must include timezone information")
        return value

    @model_validator(mode="after")
    def validate_result_consistency(self) -> Self:
        """Verify sequence numbers, references, counts, and document identity."""

        expected_section_sequences = list(range(1, len(self.sections) + 1))
        if [section.sequence for section in self.sections] != expected_section_sequences:
            raise ValueError("sections must use contiguous one-based sequence numbers")

        expected_chunk_sequences = list(range(1, len(self.chunks) + 1))
        if [chunk.sequence for chunk in self.chunks] != expected_chunk_sequences:
            raise ValueError("chunks must use contiguous one-based sequence numbers")

        chunk_by_id = {chunk.chunk_id: chunk for chunk in self.chunks}
        if len(chunk_by_id) != len(self.chunks):
            raise ValueError("chunk IDs must be unique")

        section_ids = {section.section_id for section in self.sections}
        if len(section_ids) != len(self.sections):
            raise ValueError("section IDs must be unique")

        referenced_chunk_ids: list[str] = []
        for section in self.sections:
            for chunk_id in section.chunk_ids:
                chunk = chunk_by_id.get(chunk_id)
                if chunk is None:
                    raise ValueError("section references an unknown chunk ID")
                if chunk.section_id != section.section_id:
                    raise ValueError("section references a chunk from another section")
                if chunk.section_type is not section.section_type:
                    raise ValueError("chunk section_type must match its section")
                referenced_chunk_ids.append(chunk_id)

        if referenced_chunk_ids != [chunk.chunk_id for chunk in self.chunks]:
            raise ValueError("sections must reference every chunk exactly once in order")

        if any(chunk.document_id != self.document_id for chunk in self.chunks):
            raise ValueError("all chunks must use the result document_id")

        if self.metrics.source_page_count < self.metrics.readable_page_count:
            raise ValueError("readable_page_count cannot exceed source_page_count")
        if self.metrics.section_count != len(self.sections):
            raise ValueError("metrics.section_count must equal len(sections)")
        if self.metrics.chunk_count != len(self.chunks):
            raise ValueError("metrics.chunk_count must equal len(chunks)")
        if self.metrics.chunk_character_count != sum(
            chunk.character_count for chunk in self.chunks
        ):
            raise ValueError("chunk_character_count does not match chunks")
        return self
