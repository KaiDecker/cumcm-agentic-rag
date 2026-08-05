"""Fingerprint-bound human review and formal publication for PaperCard drafts."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from cumcm_agent.cards.draft_generation_exceptions import (
    PaperCardDraftArtifactError,
)
from cumcm_agent.cards.draft_generation_schemas import (
    PaperCardDraftArtifact,
    sha256_card_payload,
)
from cumcm_agent.cards.draft_generation_store import JsonPaperCardDraftStore
from cumcm_agent.cards.enums import ReviewStatus
from cumcm_agent.cards.exceptions import CardNotFoundError, CardRepositoryError
from cumcm_agent.cards.repository import JsonPaperCardRepository
from cumcm_agent.cards.review_publication_exceptions import (
    PaperCardPublicationError,
    PaperCardReviewDecisionError,
    PaperCardReviewSourceError,
)
from cumcm_agent.cards.review_publication_schemas import (
    VERIFICATION_POLICY_VERSION,
    CardDecisionSource,
    CardReviewAction,
    CardReviewState,
    CardVerificationCheck,
    CardVerificationReport,
    PaperCardPublicationRecord,
    PaperCardPublicationResult,
    PaperCardReviewEvent,
    PaperCardReviewSummary,
    PublicationWriteAction,
    VerificationCheckStatus,
    build_card_publication_id,
    build_card_review_event_id,
)
from cumcm_agent.cards.review_publication_store import (
    JsonPaperCardPublicationStore,
    JsonPaperCardReviewStore,
)
from cumcm_agent.ingestion.hashing import sha256_file
from cumcm_agent.ingestion.promotion_aware_segmentation_schemas import (
    PromotionAwareSegmentationInputManifest,
)
from cumcm_agent.ingestion.segmentation_schemas import (
    PaperEvidenceChunk,
    PaperSegmentationResult,
)
from cumcm_agent.llm.schemas import utc_now


@dataclass(frozen=True, slots=True)
class CurrentDraftContext:
    """Current validated private inputs used by review and publication."""

    draft: PaperCardDraftArtifact
    draft_path: Path
    draft_artifact_sha256: str
    segmentation: PaperSegmentationResult | None
    manifest: PromotionAwareSegmentationInputManifest | None
    verification: CardVerificationReport


class PaperCardReviewPublicationService:
    """Review private generated cards and publish only exact approved bytes."""

    def __init__(
        self,
        private_root: Path,
        *,
        card_root: Path | None = None,
        draft_store: JsonPaperCardDraftStore | None = None,
        review_store: JsonPaperCardReviewStore | None = None,
        publication_store: JsonPaperCardPublicationStore | None = None,
        card_repository: JsonPaperCardRepository | None = None,
    ) -> None:
        self.private_root = private_root.resolve()
        resolved_card_root = (
            card_root.resolve() if card_root is not None else self.private_root.parent / "cards"
        )
        self.card_root = resolved_card_root
        self.draft_store = draft_store or JsonPaperCardDraftStore(self.private_root)
        self.review_store = review_store or JsonPaperCardReviewStore(self.private_root)
        self.publication_store = publication_store or JsonPaperCardPublicationStore(
            self.private_root
        )
        self.card_repository = card_repository or JsonPaperCardRepository(resolved_card_root)

    def list_summaries(self) -> tuple[PaperCardReviewSummary, ...]:
        """Return current review state for every private PaperCard draft."""

        return tuple(self.summary(item.document_id) for item in self.draft_store.list_results())

    def summary(self, document_id: str) -> PaperCardReviewSummary:
        """Return the effective review state for the current draft bytes."""

        context = self.inspect(document_id)
        events = self.review_store.events_for_document(document_id)
        current_events = [
            event
            for event in events
            if event.draft_artifact_sha256 == context.draft_artifact_sha256
            and event.draft_id == context.draft.draft_id
        ]
        latest_decisive = next(
            (
                event
                for event in reversed(current_events)
                if event.action is not CardReviewAction.NOTE_ADDED
            ),
            None,
        )
        state = CardReviewState.UNREVIEWED
        if latest_decisive is not None:
            state = {
                CardReviewAction.APPROVED: CardReviewState.APPROVED,
                CardReviewAction.REJECTED: CardReviewState.REJECTED,
                CardReviewAction.CORRECTION_REQUESTED: CardReviewState.CORRECTION_REQUESTED,
            }[latest_decisive.action]
        elif any(event.action is not CardReviewAction.NOTE_ADDED for event in events):
            state = CardReviewState.STALE

        return PaperCardReviewSummary(
            document_id=document_id,
            draft_id=context.draft.draft_id,
            draft_artifact_sha256=context.draft_artifact_sha256,
            state=state,
            published=self._current_draft_is_published(context),
            latest_event=latest_decisive,
            event_count=len(events),
            warnings=context.draft.warnings,
        )

    def _current_draft_is_published(self, context: CurrentDraftContext) -> bool:
        """Return whether the exact current draft has a valid publication."""

        document_id = context.draft.document_id
        if not self.publication_store.exists(document_id):
            return False
        record = self.publication_store.get(document_id)
        if (
            record.draft_id != context.draft.draft_id
            or record.draft_artifact_sha256 != context.draft_artifact_sha256
            or record.draft_card_payload_sha256 != context.draft.card_payload_sha256
            or record.segmentation_artifact_sha256 != context.draft.segmentation_artifact_sha256
            or record.segmentation_input_manifest_id != context.draft.segmentation_input_manifest_id
        ):
            return False
        try:
            card = self.card_repository.get(record.card_id)
        except CardNotFoundError:
            return False
        return (
            card.review_status is ReviewStatus.PUBLISHED
            and sha256_card_payload(card) == record.published_card_sha256
        )

    def inspect(self, document_id: str) -> CurrentDraftContext:
        """Load current draft and produce a deterministic local verification report."""

        try:
            draft = self.draft_store.get(document_id)
            draft_path = self.draft_store.artifact_path(document_id)
        except (PaperCardDraftArtifactError, ValueError) as exc:
            raise PaperCardReviewSourceError(
                f"cannot load current PaperCard draft for {document_id}"
            ) from exc
        try:
            draft_hash = sha256_file(draft_path)
        except (OSError, ValueError) as exc:
            raise PaperCardReviewSourceError(f"cannot hash current draft: {draft_path}") from exc
        segmentation, manifest, report = self._verify_sources(draft)
        return CurrentDraftContext(
            draft=draft,
            draft_path=draft_path,
            draft_artifact_sha256=draft_hash,
            segmentation=segmentation,
            manifest=manifest,
            verification=report,
        )

    def apply_action(
        self,
        document_id: str,
        *,
        action: CardReviewAction,
        reviewer: str,
        notes: Sequence[str] = (),
        decision_source: CardDecisionSource = CardDecisionSource.HUMAN,
        acknowledged_warnings: Sequence[str] = (),
        acknowledge_all_warnings: bool = False,
    ) -> tuple[PaperCardReviewEvent, bool]:
        """Append one idempotent review action for the exact current draft."""

        context = self.inspect(document_id)
        normalized_notes = _normalize_values(notes)
        if not normalized_notes:
            raise PaperCardReviewDecisionError("review actions require at least one note")
        if action is CardReviewAction.APPROVED and not context.verification.passed:
            issues = "; ".join(context.verification.blocking_issues)
            raise PaperCardReviewDecisionError(
                f"current draft failed deterministic verification: {issues}"
            )

        expected_warnings = list(context.draft.warnings)
        acknowledged = (
            expected_warnings
            if acknowledge_all_warnings
            else _normalize_values(acknowledged_warnings)
        )
        if action is CardReviewAction.APPROVED and acknowledged != expected_warnings:
            raise PaperCardReviewDecisionError(
                "approval must acknowledge every current draft warning in exact order; "
                "use --acknowledge-all-warnings after reviewing them"
            )

        event_id = build_card_review_event_id(
            document_id=document_id,
            draft_id=context.draft.draft_id,
            action=action,
            decision_source=decision_source,
            reviewer=reviewer,
            notes=normalized_notes,
            acknowledged_warnings=acknowledged,
            draft_artifact_sha256=context.draft_artifact_sha256,
            card_payload_sha256=context.draft.card_payload_sha256,
            segmentation_artifact_sha256=context.draft.segmentation_artifact_sha256,
            segmentation_input_manifest_id=context.draft.segmentation_input_manifest_id,
            verification_policy_version=VERIFICATION_POLICY_VERSION,
        )
        event = PaperCardReviewEvent(
            event_id=event_id,
            document_id=document_id,
            draft_id=context.draft.draft_id,
            action=action,
            decision_source=decision_source,
            reviewer=reviewer,
            notes=normalized_notes,
            acknowledged_warnings=acknowledged,
            draft_artifact_sha256=context.draft_artifact_sha256,
            card_payload_sha256=context.draft.card_payload_sha256,
            segmentation_artifact_sha256=context.draft.segmentation_artifact_sha256,
            segmentation_input_manifest_id=context.draft.segmentation_input_manifest_id,
            verification=context.verification,
        )
        return self.review_store.append(event)

    def publish(self, document_id: str) -> PaperCardPublicationResult:
        """Publish the exact current draft after a fresh provenance verification."""

        context = self.inspect(document_id)
        if not context.verification.passed:
            raise PaperCardPublicationError(
                "current draft failed publication verification: "
                + "; ".join(context.verification.blocking_issues)
            )

        approval = self._current_approval(document_id, context)
        if approval.decision_source not in {
            CardDecisionSource.HUMAN,
            CardDecisionSource.HUMAN_OVERRIDE,
        }:
            raise PaperCardPublicationError(
                "automated_verifier decisions cannot authorize publication"
            )
        if approval.acknowledged_warnings != context.draft.warnings:
            raise PaperCardPublicationError(
                "approval does not acknowledge the current draft warnings"
            )

        if self.publication_store.exists(document_id):
            return self._reuse_existing_publication(context, approval)

        published_card = context.draft.card.model_copy(
            update={
                "review_status": ReviewStatus.PUBLISHED,
                "updated_at": utc_now(),
            }
        )
        if not published_card.is_publishable:
            raise PaperCardPublicationError(
                "card is not publishable: " + "; ".join(published_card.publication_issues())
            )

        try:
            self.card_repository.get(published_card.card_id)
        except CardNotFoundError:
            pass
        else:
            raise PaperCardPublicationError(
                f"public card already exists without matching publication record: "
                f"{published_card.card_id}"
            )

        try:
            duplicate_report = self.card_repository.find_duplicates(published_card)
            if duplicate_report.is_duplicate:
                matched = ", ".join(item.matched_card_id for item in duplicate_report.matches)
                raise PaperCardPublicationError(
                    f"possible duplicate public PaperCard(s): {matched}"
                )
            public_path = self.card_repository.save(published_card)
        except CardRepositoryError as exc:
            raise PaperCardPublicationError(
                f"cannot write public PaperCard: {published_card.card_id}"
            ) from exc
        published_hash = sha256_card_payload(published_card)
        relative_public_path = public_path.relative_to(self.card_root).as_posix()
        record = PaperCardPublicationRecord(
            publication_id=build_card_publication_id(
                document_id=document_id,
                card_id=published_card.card_id,
                review_event_id=approval.event_id,
                draft_artifact_sha256=context.draft_artifact_sha256,
                published_card_sha256=published_hash,
            ),
            document_id=document_id,
            card_id=published_card.card_id,
            review_event_id=approval.event_id,
            decision_source=approval.decision_source,
            reviewer=approval.reviewer,
            draft_id=context.draft.draft_id,
            draft_artifact_sha256=context.draft_artifact_sha256,
            draft_card_payload_sha256=context.draft.card_payload_sha256,
            segmentation_artifact_sha256=context.draft.segmentation_artifact_sha256,
            segmentation_input_manifest_id=context.draft.segmentation_input_manifest_id,
            public_card_path=relative_public_path,
            published_card_sha256=published_hash,
        )
        try:
            self.publication_store.save(record)
        except Exception:
            self.card_repository.delete(published_card.card_id)
            raise
        return PaperCardPublicationResult(
            action=PublicationWriteAction.CREATED,
            card=published_card,
            public_path=relative_public_path,
            record=record,
        )

    def _current_approval(
        self,
        document_id: str,
        context: CurrentDraftContext,
    ) -> PaperCardReviewEvent:
        events = self.review_store.events_for_document(document_id)
        latest_decisive = next(
            (
                event
                for event in reversed(events)
                if event.draft_id == context.draft.draft_id
                and event.draft_artifact_sha256 == context.draft_artifact_sha256
                and event.action is not CardReviewAction.NOTE_ADDED
            ),
            None,
        )
        if latest_decisive is None:
            raise PaperCardPublicationError("current draft has no effective approval")
        if latest_decisive.action is not CardReviewAction.APPROVED:
            raise PaperCardPublicationError(
                f"current draft review state is {latest_decisive.action.value}, not approved"
            )
        if (
            latest_decisive.card_payload_sha256 != context.draft.card_payload_sha256
            or latest_decisive.segmentation_artifact_sha256
            != context.draft.segmentation_artifact_sha256
            or latest_decisive.segmentation_input_manifest_id
            != context.draft.segmentation_input_manifest_id
        ):
            raise PaperCardPublicationError("approval provenance does not match current draft")
        return latest_decisive

    def _reuse_existing_publication(
        self,
        context: CurrentDraftContext,
        approval: PaperCardReviewEvent,
    ) -> PaperCardPublicationResult:
        record = self.publication_store.get(context.draft.document_id)
        if (
            record.review_event_id != approval.event_id
            or record.draft_id != context.draft.draft_id
            or record.draft_artifact_sha256 != context.draft_artifact_sha256
        ):
            raise PaperCardPublicationError(
                "a different publication already exists for this document"
            )
        try:
            card = self.card_repository.get(record.card_id)
        except CardNotFoundError as exc:
            raise PaperCardPublicationError(
                "publication provenance exists but the public card is missing"
            ) from exc
        if sha256_card_payload(card) != record.published_card_sha256:
            raise PaperCardPublicationError(
                "published card bytes no longer match the publication provenance"
            )
        if card.review_status is not ReviewStatus.PUBLISHED:
            raise PaperCardPublicationError("published card has an invalid review_status")
        return PaperCardPublicationResult(
            action=PublicationWriteAction.REUSED,
            card=card,
            public_path=record.public_card_path,
            record=record,
        )

    def _verify_sources(
        self,
        draft: PaperCardDraftArtifact,
    ) -> tuple[
        PaperSegmentationResult | None,
        PromotionAwareSegmentationInputManifest | None,
        CardVerificationReport,
    ]:
        checks: list[CardVerificationCheck] = []
        blocking: list[str] = []
        warnings = list(draft.warnings)

        def add(name: str, status: VerificationCheckStatus, details: str) -> None:
            checks.append(CardVerificationCheck(name=name, status=status, details=details))
            if status is VerificationCheckStatus.FAILED:
                blocking.append(details)

        if draft.card_payload_sha256 == sha256_card_payload(draft.card):
            add("card_payload", VerificationCheckStatus.PASSED, "embedded card hash is valid")
        else:
            add("card_payload", VerificationCheckStatus.FAILED, "embedded card hash changed")

        publication_issues = list(draft.card.publication_issues())
        if publication_issues:
            add(
                "minimum_publication_fields",
                VerificationCheckStatus.FAILED,
                "missing publication fields: " + ", ".join(publication_issues),
            )
        else:
            add(
                "minimum_publication_fields",
                VerificationCheckStatus.PASSED,
                "minimum publication fields are present",
            )

        segmentation = self._load_segmentation(draft, add)
        manifest = self._load_manifest(draft, add)

        if segmentation is not None and manifest is not None:
            matching_sources = [
                source
                for source in draft.card.sources
                if source.local_document_id == draft.document_id
            ]
            source_hashes_match = bool(matching_sources) and all(
                source.file_sha256 == segmentation.source_file_sha256 for source in matching_sources
            )
            if (
                segmentation.document_id == draft.document_id == manifest.document_id
                and segmentation.source_extraction_sha256
                == draft.segmentation_source_extraction_sha256
                == manifest.resolved_extraction_sha256
                and manifest.manifest_id == draft.segmentation_input_manifest_id
                and source_hashes_match
            ):
                add(
                    "source_binding",
                    VerificationCheckStatus.PASSED,
                    "draft, segmentation, and manifest identities agree",
                )
            else:
                add(
                    "source_binding",
                    VerificationCheckStatus.FAILED,
                    "draft, segmentation, and manifest provenance disagree",
                )
            self._verify_chunks_and_evidence(draft, segmentation, add)
        else:
            add(
                "chunk_and_evidence_binding",
                VerificationCheckStatus.FAILED,
                "chunk evidence cannot be verified without current source artifacts",
            )

        if warnings:
            add(
                "draft_warnings",
                VerificationCheckStatus.WARNING,
                f"draft has {len(warnings)} warning(s) requiring explicit acknowledgement",
            )
        else:
            add("draft_warnings", VerificationCheckStatus.PASSED, "draft has no warnings")

        risk_score = 100 if blocking else min(80, len(warnings) * 20)
        return (
            segmentation,
            manifest,
            CardVerificationReport(
                checks=checks,
                risk_score=risk_score,
                blocking_issues=blocking,
                warnings=warnings,
            ),
        )

    def _load_segmentation(
        self,
        draft: PaperCardDraftArtifact,
        add: Callable[[str, VerificationCheckStatus, str], None],
    ) -> PaperSegmentationResult | None:
        path = self.private_root / draft.segmentation_artifact_path
        try:
            current_hash = sha256_file(path)
            result = PaperSegmentationResult.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError, ValidationError, ValueError):
            _add_check(
                add,
                "segmentation_artifact",
                VerificationCheckStatus.FAILED,
                f"cannot load current segmentation: {path}",
            )
            return None
        if current_hash != draft.segmentation_artifact_sha256:
            _add_check(
                add,
                "segmentation_artifact",
                VerificationCheckStatus.FAILED,
                "current segmentation SHA-256 differs from the draft",
            )
            return result
        _add_check(
            add,
            "segmentation_artifact",
            VerificationCheckStatus.PASSED,
            "current segmentation SHA-256 matches the draft",
        )
        return result

    def _load_manifest(
        self,
        draft: PaperCardDraftArtifact,
        add: Callable[[str, VerificationCheckStatus, str], None],
    ) -> PromotionAwareSegmentationInputManifest | None:
        path = self.private_root / draft.segmentation_input_manifest_path
        try:
            manifest = PromotionAwareSegmentationInputManifest.model_validate_json(
                path.read_text(encoding="utf-8")
            )
        except (OSError, UnicodeError, json.JSONDecodeError, ValidationError):
            _add_check(
                add,
                "segmentation_manifest",
                VerificationCheckStatus.FAILED,
                f"cannot load current segmentation manifest: {path}",
            )
            return None
        if manifest.manifest_id != draft.segmentation_input_manifest_id:
            _add_check(
                add,
                "segmentation_manifest",
                VerificationCheckStatus.FAILED,
                "current segmentation manifest identity differs from the draft",
            )
            return manifest
        _add_check(
            add,
            "segmentation_manifest",
            VerificationCheckStatus.PASSED,
            "current segmentation manifest matches the draft",
        )
        return manifest

    @staticmethod
    def _verify_chunks_and_evidence(
        draft: PaperCardDraftArtifact,
        segmentation: PaperSegmentationResult,
        add: Callable[[str, VerificationCheckStatus, str], None],
    ) -> None:
        chunks = {chunk.chunk_id: chunk for chunk in segmentation.chunks}
        unknown_included = [item for item in draft.included_chunk_ids if item not in chunks]
        if unknown_included:
            _add_check(
                add,
                "included_chunks",
                VerificationCheckStatus.FAILED,
                "included chunk IDs are missing from current segmentation: "
                + ", ".join(unknown_included),
            )
            return
        _add_check(
            add,
            "included_chunks",
            VerificationCheckStatus.PASSED,
            "all included chunk IDs exist in current segmentation",
        )

        source_ids = {source.source_id for source in draft.card.sources}
        issues: list[str] = []
        for method in draft.card.methods_used:
            if not method.evidence_locations:
                issues.append(f"method {method.name!r} has no evidence location")
                continue
            for location in method.evidence_locations:
                if location.source_id is not None and location.source_id not in source_ids:
                    issues.append(f"method {method.name!r} references unknown source_id")
                anchor = location.source_anchor
                if anchor is None or anchor not in draft.included_chunk_ids:
                    issues.append(f"method {method.name!r} lacks a current included chunk anchor")
                    continue
                chunk = chunks[anchor]
                if not _page_location_matches_chunk(location.page_start, location.page_end, chunk):
                    issues.append(f"method {method.name!r} page locator disagrees with {anchor}")
        if issues:
            _add_check(add, "method_evidence", VerificationCheckStatus.FAILED, "; ".join(issues))
        else:
            _add_check(
                add,
                "method_evidence",
                VerificationCheckStatus.PASSED,
                "all method evidence points to current included chunks",
            )


def _normalize_values(values: Sequence[str]) -> list[str]:
    normalized = [value.strip() for value in values if value.strip()]
    return list(dict.fromkeys(normalized))


def _page_location_matches_chunk(
    page_start: int | None,
    page_end: int | None,
    chunk: PaperEvidenceChunk,
) -> bool:
    if page_start is None:
        return True
    resolved_end = page_end if page_end is not None else page_start
    return page_start >= chunk.page_start and resolved_end <= chunk.page_end


def _add_check(
    add: Callable[[str, VerificationCheckStatus, str], None],
    name: str,
    status: VerificationCheckStatus,
    details: str,
) -> None:
    add(name, status, details)
