"""Typed schemas for fingerprint-bound PaperCard review and publication."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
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

from cumcm_agent.cards.schemas import PAPER_CARD_ID_PATTERN, PaperCard
from cumcm_agent.ingestion.schemas import DOCUMENT_ID_PATTERN, SHA256_PATTERN
from cumcm_agent.llm.schemas import utc_now

NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]

CARD_REVIEW_EVENT_ID_PATTERN = r"^card_review_[0-9a-f]{64}$"
CARD_PUBLICATION_ID_PATTERN = r"^card_publication_[0-9a-f]{64}$"
VERIFICATION_POLICY_VERSION: Literal["paper-card-review-v1"] = "paper-card-review-v1"


class CardReviewAction(StrEnum):
    """Append-only actions supported by the PaperCard review ledger."""

    APPROVED = "approved"
    REJECTED = "rejected"
    CORRECTION_REQUESTED = "correction_requested"
    NOTE_ADDED = "note_added"


class CardDecisionSource(StrEnum):
    """Actor class responsible for one review decision."""

    HUMAN = "human"
    AUTOMATED_VERIFIER = "automated_verifier"
    HUMAN_OVERRIDE = "human_override"


class CardReviewState(StrEnum):
    """Effective state for the current draft bytes."""

    UNREVIEWED = "unreviewed"
    APPROVED = "approved"
    REJECTED = "rejected"
    CORRECTION_REQUESTED = "correction_requested"
    STALE = "stale"


class VerificationCheckStatus(StrEnum):
    """Result of one deterministic publication check."""

    PASSED = "passed"
    WARNING = "warning"
    FAILED = "failed"


class PublicationWriteAction(StrEnum):
    """Outcome of a publication request."""

    CREATED = "created"
    REUSED = "reused"


class CardReviewModel(BaseModel):
    """Strict base configuration for review artifacts."""

    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        str_strip_whitespace=True,
    )


class CardVerificationCheck(CardReviewModel):
    """One deterministic check performed against current local evidence."""

    name: NonEmptyText
    status: VerificationCheckStatus
    details: NonEmptyText


class CardVerificationReport(CardReviewModel):
    """Versioned deterministic report used by reviewers and publishers."""

    policy_version: Literal["paper-card-review-v1"] = VERIFICATION_POLICY_VERSION
    verifier: Literal["deterministic-local"] = "deterministic-local"
    verifier_model: NonEmptyText | None = None
    checked_at: datetime = Field(default_factory=utc_now)
    checks: list[CardVerificationCheck] = Field(min_length=1)
    risk_score: int = Field(ge=0, le=100)
    blocking_issues: list[NonEmptyText] = Field(default_factory=list)
    warnings: list[NonEmptyText] = Field(default_factory=list)

    @field_validator("checked_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        """Reject ambiguous timestamps."""

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("checked_at must include timezone information")
        return value

    @model_validator(mode="after")
    def validate_report(self) -> Self:
        """Keep aggregate issues consistent with check statuses."""

        failed = [
            check.details for check in self.checks if check.status is VerificationCheckStatus.FAILED
        ]
        if bool(failed) != bool(self.blocking_issues):
            raise ValueError("blocking_issues must reflect failed verification checks")
        if self.blocking_issues and self.risk_score < 100:
            raise ValueError("blocking verification failures require risk_score=100")
        return self

    @property
    def passed(self) -> bool:
        """Return whether publication has no deterministic blocking issue."""

        return not self.blocking_issues


class PaperCardReviewEvent(CardReviewModel):
    """One immutable review action bound to exact private draft bytes."""

    schema_version: Literal["1.0"] = "1.0"
    event_id: str = Field(pattern=CARD_REVIEW_EVENT_ID_PATTERN)
    document_id: str = Field(pattern=DOCUMENT_ID_PATTERN)
    draft_id: NonEmptyText
    action: CardReviewAction
    decision_source: CardDecisionSource
    reviewer: NonEmptyText
    notes: list[NonEmptyText] = Field(default_factory=list)
    acknowledged_warnings: list[NonEmptyText] = Field(default_factory=list)

    draft_artifact_sha256: str = Field(pattern=SHA256_PATTERN)
    card_payload_sha256: str = Field(pattern=SHA256_PATTERN)
    segmentation_artifact_sha256: str = Field(pattern=SHA256_PATTERN)
    segmentation_input_manifest_id: NonEmptyText
    verification: CardVerificationReport
    created_at: datetime = Field(default_factory=utc_now)

    @field_validator(
        "draft_artifact_sha256",
        "card_payload_sha256",
        "segmentation_artifact_sha256",
    )
    @classmethod
    def normalize_hashes(cls, value: str) -> str:
        """Normalize hexadecimal hashes."""

        return value.lower()

    @field_validator("created_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        """Reject ambiguous timestamps."""

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("created_at must include timezone information")
        return value

    @model_validator(mode="after")
    def validate_event(self) -> Self:
        """Verify notes, approval policy, and deterministic identity."""

        if not self.notes:
            raise ValueError("review actions require at least one note")
        if self.action is CardReviewAction.APPROVED and not self.verification.passed:
            raise ValueError("approval requires a passing verification report")
        expected = build_card_review_event_id(
            document_id=self.document_id,
            draft_id=self.draft_id,
            action=self.action,
            decision_source=self.decision_source,
            reviewer=self.reviewer,
            notes=self.notes,
            acknowledged_warnings=self.acknowledged_warnings,
            draft_artifact_sha256=self.draft_artifact_sha256,
            card_payload_sha256=self.card_payload_sha256,
            segmentation_artifact_sha256=self.segmentation_artifact_sha256,
            segmentation_input_manifest_id=self.segmentation_input_manifest_id,
            verification_policy_version=self.verification.policy_version,
        )
        if self.event_id != expected:
            raise ValueError("event_id does not match review payload")
        return self


class PaperCardReviewSummary(CardReviewModel):
    """Current review state and provenance for one private draft."""

    document_id: str = Field(pattern=DOCUMENT_ID_PATTERN)
    draft_id: NonEmptyText
    draft_artifact_sha256: str = Field(pattern=SHA256_PATTERN)
    state: CardReviewState
    published: bool = False
    latest_event: PaperCardReviewEvent | None = None
    event_count: int = Field(ge=0)
    warnings: list[NonEmptyText] = Field(default_factory=list)


class PaperCardPublicationRecord(CardReviewModel):
    """Private immutable provenance for one formal public-card publication."""

    schema_version: Literal["1.0"] = "1.0"
    publication_id: str = Field(pattern=CARD_PUBLICATION_ID_PATTERN)
    document_id: str = Field(pattern=DOCUMENT_ID_PATTERN)
    card_id: str = Field(pattern=PAPER_CARD_ID_PATTERN)
    review_event_id: str = Field(pattern=CARD_REVIEW_EVENT_ID_PATTERN)
    decision_source: CardDecisionSource
    reviewer: NonEmptyText

    draft_id: NonEmptyText
    draft_artifact_sha256: str = Field(pattern=SHA256_PATTERN)
    draft_card_payload_sha256: str = Field(pattern=SHA256_PATTERN)
    segmentation_artifact_sha256: str = Field(pattern=SHA256_PATTERN)
    segmentation_input_manifest_id: NonEmptyText
    verification_policy_version: Literal["paper-card-review-v1"] = VERIFICATION_POLICY_VERSION

    public_card_path: NonEmptyText
    published_card_sha256: str = Field(pattern=SHA256_PATTERN)
    published_at: datetime = Field(default_factory=utc_now)

    @field_validator(
        "draft_artifact_sha256",
        "draft_card_payload_sha256",
        "segmentation_artifact_sha256",
        "published_card_sha256",
    )
    @classmethod
    def normalize_hashes(cls, value: str) -> str:
        """Normalize hexadecimal hashes."""

        return value.lower()

    @field_validator("published_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        """Reject ambiguous timestamps."""

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("published_at must include timezone information")
        return value

    @model_validator(mode="after")
    def validate_identity(self) -> Self:
        """Verify deterministic publication identity."""

        expected = build_card_publication_id(
            document_id=self.document_id,
            card_id=self.card_id,
            review_event_id=self.review_event_id,
            draft_artifact_sha256=self.draft_artifact_sha256,
            published_card_sha256=self.published_card_sha256,
        )
        if self.publication_id != expected:
            raise ValueError("publication_id does not match publication payload")
        return self


class PaperCardPublicationResult(CardReviewModel):
    """Result returned by an idempotent publication request."""

    action: PublicationWriteAction
    card: PaperCard
    public_path: NonEmptyText
    record: PaperCardPublicationRecord


def build_card_review_event_id(
    *,
    document_id: str,
    draft_id: str,
    action: CardReviewAction,
    decision_source: CardDecisionSource,
    reviewer: str,
    notes: list[str],
    acknowledged_warnings: list[str],
    draft_artifact_sha256: str,
    card_payload_sha256: str,
    segmentation_artifact_sha256: str,
    segmentation_input_manifest_id: str,
    verification_policy_version: str,
) -> str:
    """Build a deterministic idempotency identity for one review action."""

    payload = {
        "acknowledged_warnings": acknowledged_warnings,
        "action": action.value,
        "card_payload_sha256": card_payload_sha256.lower(),
        "decision_source": decision_source.value,
        "document_id": document_id,
        "draft_artifact_sha256": draft_artifact_sha256.lower(),
        "draft_id": draft_id,
        "notes": notes,
        "reviewer": reviewer,
        "segmentation_artifact_sha256": segmentation_artifact_sha256.lower(),
        "segmentation_input_manifest_id": segmentation_input_manifest_id,
        "verification_policy_version": verification_policy_version,
    }
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return f"card_review_{hashlib.sha256(canonical).hexdigest()}"


def build_card_publication_id(
    *,
    document_id: str,
    card_id: str,
    review_event_id: str,
    draft_artifact_sha256: str,
    published_card_sha256: str,
) -> str:
    """Build a deterministic identity for one exact publication."""

    payload = {
        "card_id": card_id,
        "document_id": document_id,
        "draft_artifact_sha256": draft_artifact_sha256.lower(),
        "published_card_sha256": published_card_sha256.lower(),
        "review_event_id": review_event_id,
    }
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return f"card_publication_{hashlib.sha256(canonical).hexdigest()}"
