"""Typed outcomes and reports for PDF ingestion orchestration."""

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
from cumcm_agent.ingestion.enums import IngestionStatus
from cumcm_agent.ingestion.schemas import DOCUMENT_ID_PATTERN

NonEmptyText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]


def utc_now() -> datetime:
    """Return the current timezone-aware UTC time."""

    return datetime.now(UTC)


class PdfIngestionOutcome(StrEnum):
    """Result of processing one PDF manifest record."""

    EXTRACTED = "extracted"
    REUSED = "reused"
    FAILED = "failed"


class RegistrationAction(StrEnum):
    """How the source-document record was obtained."""

    REGISTERED = "registered"
    REUSED = "reused"


class PipelineModel(BaseModel):
    """Base Pydantic configuration for pipeline reports."""

    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        str_strip_whitespace=True,
    )


class PdfIngestionItemResult(PipelineModel):
    """Persistable result for one manifest item."""

    document_id: str = Field(pattern=DOCUMENT_ID_PATTERN)
    outcome: PdfIngestionOutcome
    registration_action: RegistrationAction | None = None
    status_before: IngestionStatus | None = None
    status_after: IngestionStatus | None = None
    source_path: NonEmptyText | None = None
    artifact_path: NonEmptyText | None = None
    evidence_level: EvidenceLevel | None = None
    page_count: int | None = Field(default=None, ge=1)
    total_characters: int | None = Field(default=None, ge=0)
    warning_count: int | None = Field(default=None, ge=0)
    error_type: NonEmptyText | None = None
    error_message: str | None = Field(default=None, max_length=1000)

    @field_validator("error_message")
    @classmethod
    def normalize_error_message(cls, value: str | None) -> str | None:
        """Normalize optional error text."""

        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("error_message cannot be empty")
        return normalized

    @model_validator(mode="after")
    def validate_outcome_fields(self) -> Self:
        """Require success metadata or failure metadata as appropriate."""

        if self.outcome is PdfIngestionOutcome.FAILED:
            if self.error_type is None or self.error_message is None:
                raise ValueError("failed results require error_type and error_message")
        else:
            required = {
                "registration_action": self.registration_action,
                "status_after": self.status_after,
                "source_path": self.source_path,
                "artifact_path": self.artifact_path,
                "evidence_level": self.evidence_level,
                "page_count": self.page_count,
                "total_characters": self.total_characters,
                "warning_count": self.warning_count,
            }
            missing = [name for name, value in required.items() if value is None]
            if missing:
                raise ValueError("successful results require " + ", ".join(missing))
            if self.status_after is not IngestionStatus.EXTRACTED:
                raise ValueError("successful results require status_after=extracted")
            if self.error_type is not None or self.error_message is not None:
                raise ValueError("successful results cannot contain error fields")

        return self


class PdfIngestionBatchReport(PipelineModel):
    """Batch summary for one JSONL PDF ingestion run."""

    schema_version: Literal["1.0"] = "1.0"
    run_id: str = Field(pattern=r"^pdf_run_[a-z0-9][a-z0-9_-]*$")
    manifest_path: NonEmptyText
    started_at: datetime
    completed_at: datetime
    total_count: int = Field(ge=0)
    extracted_count: int = Field(ge=0)
    reused_count: int = Field(ge=0)
    failed_count: int = Field(ge=0)
    items: list[PdfIngestionItemResult] = Field(default_factory=list)

    @field_validator("started_at", "completed_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        """Reject naive report timestamps."""

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("report timestamps must include timezone information")
        return value

    @model_validator(mode="after")
    def validate_counts(self) -> Self:
        """Ensure report totals agree with item outcomes."""

        if self.completed_at < self.started_at:
            raise ValueError("completed_at cannot be earlier than started_at")
        if self.total_count != len(self.items):
            raise ValueError("total_count must equal len(items)")

        expected_extracted = sum(
            item.outcome is PdfIngestionOutcome.EXTRACTED for item in self.items
        )
        expected_reused = sum(item.outcome is PdfIngestionOutcome.REUSED for item in self.items)
        expected_failed = sum(item.outcome is PdfIngestionOutcome.FAILED for item in self.items)
        if self.extracted_count != expected_extracted:
            raise ValueError("extracted_count does not match items")
        if self.reused_count != expected_reused:
            raise ValueError("reused_count does not match items")
        if self.failed_count != expected_failed:
            raise ValueError("failed_count does not match items")
        if self.total_count != (self.extracted_count + self.reused_count + self.failed_count):
            raise ValueError("outcome counts must sum to total_count")

        return self
