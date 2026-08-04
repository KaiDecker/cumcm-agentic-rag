"""Typed schemas for private visual-enhancement human adjudication."""

from __future__ import annotations

import hashlib
import json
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

from cumcm_agent.ingestion.schemas import DOCUMENT_ID_PATTERN, SHA256_PATTERN
from cumcm_agent.ingestion.visual_review_schemas import (
    QUEUE_ITEM_ID_PATTERN,
    VisualReviewStatus,
    utc_now,
)
from cumcm_agent.llm.schemas import LlmProviderName

NonEmptyText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]
EVENT_ID_PATTERN = r"^visual_review_[0-9a-f]{64}$"


def _normalized_identity_text(value: str) -> str:
    """Normalize human-entered text for deterministic event identity."""

    return " ".join(value.split()).casefold()


class VisualAdjudicationAction(StrEnum):
    """Append-only human actions for one visual-enhancement artifact."""

    APPROVED = "approved"
    REJECTED = "rejected"
    CORRECTION_REQUESTED = "correction_requested"
    NOTE_ADDED = "note_added"


class EffectiveVisualReviewState(StrEnum):
    """Effective human-review state for the current artifact bytes."""

    UNREVIEWED = "unreviewed"
    APPROVED = "approved"
    REJECTED = "rejected"
    CORRECTION_REQUESTED = "correction_requested"
    STALE = "stale"


class VisualAdjudicationModel(BaseModel):
    """Strict validation shared by private adjudication records."""

    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        str_strip_whitespace=True,
    )


def build_visual_review_event_id(
    *,
    queue_item_id: str,
    artifact_sha256: str,
    action: VisualAdjudicationAction,
    reviewer: str,
    notes: list[str] | tuple[str, ...],
) -> str:
    """Build a stable identity excluding the observation timestamp."""

    payload = {
        "action": action.value,
        "artifact_sha256": artifact_sha256.lower(),
        "notes": [_normalized_identity_text(note) for note in notes],
        "queue_item_id": queue_item_id,
        "reviewer": _normalized_identity_text(reviewer),
    }
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return f"visual_review_{hashlib.sha256(canonical).hexdigest()}"


class VisualAdjudicationEvent(VisualAdjudicationModel):
    """One immutable review-ledger event bound to exact artifact bytes."""

    schema_version: Literal["1.0"] = "1.0"
    event_id: str = Field(pattern=EVENT_ID_PATTERN)
    queue_item_id: str = Field(pattern=QUEUE_ITEM_ID_PATTERN)
    document_id: str = Field(pattern=DOCUMENT_ID_PATTERN)
    page_number: int = Field(ge=1)
    action: VisualAdjudicationAction
    reviewer: NonEmptyText
    reviewed_at: datetime = Field(default_factory=utc_now)
    notes: list[NonEmptyText] = Field(default_factory=list)
    artifact_private_path: NonEmptyText
    artifact_sha256: str = Field(pattern=SHA256_PATTERN)

    @field_validator("artifact_private_path")
    @classmethod
    def validate_artifact_private_path(cls, value: str) -> str:
        """Require a portable visual-enhancement JSON path."""

        normalized = value.strip().replace("\\", "/")
        path = PurePosixPath(normalized)
        if (
            path.is_absolute()
            or any(part in {"", ".", ".."} for part in path.parts)
            or path.parts[:2] != ("visual_enhancements", "pdf")
            or path.suffix != ".json"
        ):
            raise ValueError("artifact_private_path must be under visual_enhancements/pdf/")
        return path.as_posix()

    @field_validator("artifact_sha256")
    @classmethod
    def normalize_sha256(cls, value: str) -> str:
        """Normalize hexadecimal hashes to lowercase."""

        return value.lower()

    @field_validator("reviewed_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        """Reject ambiguous naive review timestamps."""

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("reviewed_at must include timezone information")
        return value

    @field_validator("notes")
    @classmethod
    def require_unique_notes(cls, value: list[str]) -> list[str]:
        """Reject duplicate normalized notes while preserving user order."""

        normalized = [_normalized_identity_text(note) for note in value]
        if len(normalized) != len(set(normalized)):
            raise ValueError("review notes must be unique")
        return value

    @model_validator(mode="after")
    def validate_action_and_identity(self) -> Self:
        """Require action notes and verify deterministic event identity."""

        if (
            self.action
            in {
                VisualAdjudicationAction.REJECTED,
                VisualAdjudicationAction.CORRECTION_REQUESTED,
                VisualAdjudicationAction.NOTE_ADDED,
            }
            and not self.notes
        ):
            raise ValueError(f"{self.action.value} requires at least one note")

        expected_id = build_visual_review_event_id(
            queue_item_id=self.queue_item_id,
            artifact_sha256=self.artifact_sha256,
            action=self.action,
            reviewer=self.reviewer,
            notes=self.notes,
        )
        if self.event_id != expected_id:
            raise ValueError("event_id does not match the canonical action payload")
        return self

    def identity_payload(self) -> dict[str, object]:
        """Return fields participating in deterministic idempotency."""

        return {
            "queue_item_id": self.queue_item_id,
            "artifact_sha256": self.artifact_sha256,
            "action": self.action.value,
            "reviewer": _normalized_identity_text(self.reviewer),
            "notes": [_normalized_identity_text(note) for note in self.notes],
        }


class EffectiveVisualReview(VisualAdjudicationModel):
    """Effective decision derived for the current visual artifact."""

    queue_item_id: str = Field(pattern=QUEUE_ITEM_ID_PATTERN)
    artifact_sha256: str = Field(pattern=SHA256_PATTERN)
    state: EffectiveVisualReviewState
    current_event: VisualAdjudicationEvent | None = None
    history_count: int = Field(ge=0)
    stale_decision_count: int = Field(ge=0)

    @field_validator("artifact_sha256")
    @classmethod
    def normalize_sha256(cls, value: str) -> str:
        return value.lower()


class VisualAdjudicationListItem(VisualAdjudicationModel):
    """Compact review item used by list output."""

    queue_item_id: str = Field(pattern=QUEUE_ITEM_ID_PATTERN)
    document_id: str = Field(pattern=DOCUMENT_ID_PATTERN)
    page_number: int = Field(ge=1)
    queue_status: VisualReviewStatus
    effective_state: EffectiveVisualReviewState
    provider: LlmProviderName
    model: NonEmptyText
    artifact_sha256: str = Field(pattern=SHA256_PATTERN)
    warning_count: int = Field(ge=0)
    review_required: bool
    artifact_private_path: NonEmptyText

    @field_validator("artifact_sha256")
    @classmethod
    def normalize_sha256(cls, value: str) -> str:
        return value.lower()


class VisualAdjudicationDetail(VisualAdjudicationModel):
    """Human-readable comparison view for one queued page."""

    queue_item_id: str = Field(pattern=QUEUE_ITEM_ID_PATTERN)
    document_id: str = Field(pattern=DOCUMENT_ID_PATTERN)
    page_number: int = Field(ge=1)
    queue_status: VisualReviewStatus
    effective_review: EffectiveVisualReview
    source_private_path: NonEmptyText
    extraction_artifact_path: NonEmptyText
    extraction_text_excerpt: str
    rendered_image_private_path: NonEmptyText
    artifact_private_path: NonEmptyText
    artifact_sha256: str = Field(pattern=SHA256_PATTERN)
    provider: LlmProviderName
    model: NonEmptyText
    transcription_markdown: str
    latex_blocks: list[str]
    table_markdown: list[str]
    code_blocks: list[str]
    visual_summary: NonEmptyText
    confidence: NonEmptyText
    review_required: bool
    warnings: list[str]
    history: list[VisualAdjudicationEvent]

    @field_validator("artifact_sha256")
    @classmethod
    def normalize_sha256(cls, value: str) -> str:
        return value.lower()


class VisualAdjudicationCommandResult(VisualAdjudicationModel):
    """Result of one idempotent ledger action."""

    event: VisualAdjudicationEvent
    event_created: bool
    queue_status: VisualReviewStatus
    effective_review: EffectiveVisualReview
