"""Typed results for deterministic PDF manifest generation."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from cumcm_agent.ingestion.schemas import SHA256_PATTERN, DocumentImportRecord

NonEmptyText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]


class PdfManifestIssueCode(StrEnum):
    """Validation issue found while inspecting the upload tree."""

    INVALID_LAYOUT = "invalid_layout"
    INVALID_YEAR_DIRECTORY = "invalid_year_directory"
    INVALID_PROBLEM_DIRECTORY = "invalid_problem_directory"
    INVALID_FILENAME = "invalid_filename"
    FOLDER_CODE_MISMATCH = "folder_code_mismatch"
    DUPLICATE_DOCUMENT_ID = "duplicate_document_id"
    DUPLICATE_FILE_CONTENT = "duplicate_file_content"


class ManifestGenerationModel(BaseModel):
    """Base Pydantic configuration for manifest generation."""

    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        str_strip_whitespace=True,
    )


class PdfManifestIssue(ManifestGenerationModel):
    """One deterministic validation issue for an uploaded PDF."""

    code: PdfManifestIssueCode
    relative_path: NonEmptyText
    message: NonEmptyText
    related_paths: tuple[NonEmptyText, ...] = ()


class PdfManifestCandidate(ManifestGenerationModel):
    """One valid PDF candidate and its generated import record."""

    relative_path: NonEmptyText
    file_sha256: str = Field(pattern=SHA256_PATTERN)
    file_size_bytes: int = Field(gt=0)
    record: DocumentImportRecord

    @model_validator(mode="after")
    def require_matching_path(self) -> Self:
        """Keep the candidate path identical to the manifest record path."""

        if self.record.pdf_path != self.relative_path:
            raise ValueError("candidate relative_path must equal record.pdf_path")
        return self


class PdfManifestGenerationResult(ManifestGenerationModel):
    """Complete inspection result for one year-bounded PDF corpus."""

    start_year: int = Field(ge=1800, le=2100)
    end_year: int = Field(ge=1800, le=2100)
    scanned_pdf_count: int = Field(ge=0)
    selected_pdf_count: int = Field(ge=0)
    skipped_out_of_range_count: int = Field(ge=0)
    candidates: tuple[PdfManifestCandidate, ...] = ()
    issues: tuple[PdfManifestIssue, ...] = ()

    @model_validator(mode="after")
    def validate_counts(self) -> Self:
        """Ensure summary counts agree with candidate and issue data."""

        if self.end_year < self.start_year:
            raise ValueError("end_year cannot be earlier than start_year")
        if self.scanned_pdf_count != (self.selected_pdf_count + self.skipped_out_of_range_count):
            raise ValueError("scanned count must equal selected plus skipped counts")
        if self.selected_pdf_count != len(self.candidates) + len(
            {issue.relative_path for issue in self.issues}
        ):
            raise ValueError("selected count must account for candidates and invalid paths")
        return self

    @property
    def is_valid(self) -> bool:
        """Return whether the inspected corpus can be written as a manifest."""

        return not self.issues

    @property
    def records(self) -> tuple[DocumentImportRecord, ...]:
        """Return generated records in deterministic corpus order."""

        return tuple(candidate.record for candidate in self.candidates)
