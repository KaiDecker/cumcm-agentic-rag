"""Human adjudication of private visual-enhancement artifacts."""

from __future__ import annotations

from pathlib import Path

from cumcm_agent.ingestion.extraction_store import JsonPdfExtractionStore
from cumcm_agent.ingestion.hashing import sha256_file
from cumcm_agent.ingestion.visual_adjudication_exceptions import (
    VisualAdjudicationArtifactMismatchError,
    VisualAdjudicationItemNotFoundError,
)
from cumcm_agent.ingestion.visual_adjudication_schemas import (
    EffectiveVisualReview,
    EffectiveVisualReviewState,
    VisualAdjudicationAction,
    VisualAdjudicationCommandResult,
    VisualAdjudicationDetail,
    VisualAdjudicationEvent,
    VisualAdjudicationListItem,
    build_visual_review_event_id,
)
from cumcm_agent.ingestion.visual_adjudication_store import (
    JsonVisualAdjudicationStore,
)
from cumcm_agent.ingestion.visual_enhancement_schemas import (
    VisualEnhancementArtifact,
)
from cumcm_agent.ingestion.visual_enhancement_store import (
    JsonVisualEnhancementStore,
)
from cumcm_agent.ingestion.visual_review_schemas import (
    VisualReviewQueueItem,
    VisualReviewStatus,
    utc_now,
)
from cumcm_agent.ingestion.visual_review_store import JsonVisualReviewQueueStore

_DECISIVE_ACTIONS = {
    VisualAdjudicationAction.APPROVED,
    VisualAdjudicationAction.REJECTED,
    VisualAdjudicationAction.CORRECTION_REQUESTED,
}

_ACTION_TO_STATE = {
    VisualAdjudicationAction.APPROVED: EffectiveVisualReviewState.APPROVED,
    VisualAdjudicationAction.REJECTED: EffectiveVisualReviewState.REJECTED,
    VisualAdjudicationAction.CORRECTION_REQUESTED: (
        EffectiveVisualReviewState.CORRECTION_REQUESTED
    ),
}

_ACTION_TO_QUEUE_STATUS = {
    VisualAdjudicationAction.APPROVED: VisualReviewStatus.APPROVED,
    VisualAdjudicationAction.REJECTED: VisualReviewStatus.REJECTED,
    VisualAdjudicationAction.CORRECTION_REQUESTED: (VisualReviewStatus.CORRECTION_REQUESTED),
}


class VisualAdjudicationService:
    """Review model-derived page evidence without modifying the artifact."""

    def __init__(
        self,
        private_root: Path,
        *,
        queue_store: JsonVisualReviewQueueStore | None = None,
        artifact_store: JsonVisualEnhancementStore | None = None,
        extraction_store: JsonPdfExtractionStore | None = None,
        ledger_store: JsonVisualAdjudicationStore | None = None,
    ) -> None:
        self.private_root = private_root.resolve()
        self.queue_store = queue_store or JsonVisualReviewQueueStore(self.private_root)
        self.artifact_store = artifact_store or JsonVisualEnhancementStore(self.private_root)
        self.extraction_store = extraction_store or JsonPdfExtractionStore(self.private_root)
        self.ledger_store = ledger_store or JsonVisualAdjudicationStore(self.private_root)

    def list_items(
        self,
        *,
        statuses: set[str] | None = None,
        document_id: str | None = None,
        provider: str | None = None,
        limit: int = 50,
        include_all: bool = False,
    ) -> tuple[VisualAdjudicationListItem, ...]:
        """List reviewable items with their effective current state."""

        if limit < 1:
            raise ValueError("limit must be positive")

        events = self.ledger_store.load()
        rows: list[VisualAdjudicationListItem] = []
        artifact_expected_statuses = {
            VisualReviewStatus.COMPLETED,
            VisualReviewStatus.NEEDS_REVIEW,
            VisualReviewStatus.APPROVED,
            VisualReviewStatus.REJECTED,
            VisualReviewStatus.CORRECTION_REQUESTED,
        }
        default_review_statuses = {
            VisualReviewStatus.NEEDS_REVIEW,
            VisualReviewStatus.APPROVED,
            VisualReviewStatus.REJECTED,
            VisualReviewStatus.CORRECTION_REQUESTED,
        }
        for item in self.queue_store.load():
            if document_id is not None and item.document_id != document_id:
                continue
            if not include_all and statuses is None and item.status not in default_review_statuses:
                continue
            if not self.artifact_store.exists(item.document_id, item.page_number):
                if item.status in artifact_expected_statuses:
                    self.artifact_store.get(item.document_id, item.page_number)
                continue

            artifact, artifact_path, artifact_hash = self._artifact_context(item)
            effective = self._effective_review(
                item.queue_item_id,
                artifact_hash,
                events,
            )
            if provider is not None and artifact.provider.value != provider:
                continue
            if not include_all and not (
                item.status is VisualReviewStatus.NEEDS_REVIEW
                or effective.state
                in {
                    EffectiveVisualReviewState.APPROVED,
                    EffectiveVisualReviewState.REJECTED,
                    EffectiveVisualReviewState.CORRECTION_REQUESTED,
                    EffectiveVisualReviewState.STALE,
                }
            ):
                continue
            if statuses is not None and (
                item.status.value not in statuses and effective.state.value not in statuses
            ):
                continue

            rows.append(
                VisualAdjudicationListItem(
                    queue_item_id=item.queue_item_id,
                    document_id=item.document_id,
                    page_number=item.page_number,
                    queue_status=item.status,
                    effective_state=effective.state,
                    provider=artifact.provider,
                    model=artifact.model,
                    artifact_sha256=artifact_hash,
                    warning_count=len(artifact.result.warnings),
                    review_required=artifact.result.review_required,
                    artifact_private_path=self._relative_private_path(artifact_path),
                )
            )

        rows.sort(key=lambda row: row.queue_item_id)
        return tuple(rows[:limit])

    def show(
        self,
        queue_item_id: str,
        *,
        excerpt_chars: int = 2000,
    ) -> VisualAdjudicationDetail:
        """Build a bounded comparison view for one queue item."""

        if not 1 <= excerpt_chars <= 20000:
            raise ValueError("excerpt_chars must be between 1 and 20000")

        item = self._queue_item(queue_item_id)
        artifact, artifact_path, artifact_hash = self._artifact_context(item)
        events = self.ledger_store.load()
        history = [event for event in events if event.queue_item_id == item.queue_item_id]
        effective = self._effective_review(
            item.queue_item_id,
            artifact_hash,
            events,
        )

        extraction_path = self.extraction_store.extraction_root / f"{item.document_id}.json"
        if not extraction_path.is_file():
            raise VisualAdjudicationArtifactMismatchError(
                f"extraction artifact is missing: {item.extraction_artifact_path}"
            )
        if sha256_file(extraction_path) != item.extraction_artifact_sha256:
            raise VisualAdjudicationArtifactMismatchError(
                "current extraction artifact hash does not match the queue"
            )
        extraction = self.extraction_store.get(item.document_id)
        if extraction.document_id != item.document_id:
            raise VisualAdjudicationArtifactMismatchError("extraction document identity mismatch")
        if extraction.source_file_sha256 != item.source_file_sha256:
            raise VisualAdjudicationArtifactMismatchError("extraction source hash mismatch")
        if item.page_number > len(extraction.pages):
            raise VisualAdjudicationArtifactMismatchError(
                "queued page no longer exists in extraction artifact"
            )
        page = extraction.pages[item.page_number - 1]
        if page.page_number != item.page_number:
            raise VisualAdjudicationArtifactMismatchError("extraction page numbering mismatch")

        image_path = (self.private_root / artifact.rendered_page.image_private_path).resolve()
        if (
            not image_path.is_relative_to(self.private_root)
            or not image_path.is_file()
            or sha256_file(image_path) != artifact.rendered_page.image_sha256
        ):
            raise VisualAdjudicationArtifactMismatchError(
                "rendered image is missing or does not match its recorded hash"
            )

        result = artifact.result
        return VisualAdjudicationDetail(
            queue_item_id=item.queue_item_id,
            document_id=item.document_id,
            page_number=item.page_number,
            queue_status=item.status,
            effective_review=effective,
            source_private_path=item.source_private_path,
            extraction_artifact_path=item.extraction_artifact_path,
            extraction_text_excerpt=page.text[:excerpt_chars],
            rendered_image_private_path=artifact.rendered_page.image_private_path,
            artifact_private_path=self._relative_private_path(artifact_path),
            artifact_sha256=artifact_hash,
            provider=artifact.provider,
            model=artifact.model,
            transcription_markdown=result.transcription_markdown,
            latex_blocks=list(result.latex_blocks),
            table_markdown=list(result.table_markdown),
            code_blocks=list(result.code_blocks),
            visual_summary=result.visual_summary,
            confidence=result.confidence.value,
            review_required=result.review_required,
            warnings=list(result.warnings),
            history=history,
        )

    def apply_action(
        self,
        queue_item_id: str,
        *,
        action: VisualAdjudicationAction,
        reviewer: str,
        notes: list[str] | tuple[str, ...] = (),
    ) -> VisualAdjudicationCommandResult:
        """Persist an idempotent action, then update the queue-state cache."""

        queue = list(self.queue_store.load())
        by_id = {item.queue_item_id: index for index, item in enumerate(queue)}
        if queue_item_id not in by_id:
            raise VisualAdjudicationItemNotFoundError(
                f"visual-review queue item not found: {queue_item_id}"
            )

        item = queue[by_id[queue_item_id]]
        _, artifact_path, artifact_hash = self._artifact_context(item)
        event = VisualAdjudicationEvent(
            event_id=build_visual_review_event_id(
                queue_item_id=item.queue_item_id,
                artifact_sha256=artifact_hash,
                action=action,
                reviewer=reviewer,
                notes=notes,
            ),
            queue_item_id=item.queue_item_id,
            document_id=item.document_id,
            page_number=item.page_number,
            action=action,
            reviewer=reviewer,
            notes=list(notes),
            artifact_private_path=self._relative_private_path(artifact_path),
            artifact_sha256=artifact_hash,
        )

        persisted_event, created = self.ledger_store.append(event)

        target_status = _ACTION_TO_QUEUE_STATUS.get(action)
        if target_status is not None and (
            item.status is not target_status or item.resolution is not None
        ):
            queue[by_id[queue_item_id]] = item.model_copy(
                update={
                    "status": target_status,
                    "resolution": None,
                    "updated_at": utc_now(),
                }
            )
            self.queue_store.save(queue)

        updated_item = queue[by_id[queue_item_id]]
        effective = self._effective_review(
            queue_item_id,
            artifact_hash,
            self.ledger_store.load(),
        )
        return VisualAdjudicationCommandResult(
            event=persisted_event,
            event_created=created,
            queue_status=updated_item.status,
            effective_review=effective,
        )

    def _queue_item(self, queue_item_id: str) -> VisualReviewQueueItem:
        for item in self.queue_store.load():
            if item.queue_item_id == queue_item_id:
                return item
        raise VisualAdjudicationItemNotFoundError(
            f"visual-review queue item not found: {queue_item_id}"
        )

    def _artifact_context(
        self,
        item: VisualReviewQueueItem,
    ) -> tuple[VisualEnhancementArtifact, Path, str]:
        artifact_path = self.artifact_store.artifact_path(
            item.document_id,
            item.page_number,
        )
        artifact = self.artifact_store.get(item.document_id, item.page_number)
        artifact_hash = sha256_file(artifact_path)

        mismatches = []
        if artifact.queue_item_id != item.queue_item_id:
            mismatches.append("queue item")
        if artifact.document_id != item.document_id:
            mismatches.append("document")
        if artifact.page_number != item.page_number:
            mismatches.append("page")
        if artifact.source_private_path != item.source_private_path:
            mismatches.append("source path")
        if artifact.source_file_sha256 != item.source_file_sha256:
            mismatches.append("source hash")
        if artifact.extraction_artifact_path != item.extraction_artifact_path:
            mismatches.append("extraction path")
        if artifact.extraction_artifact_sha256 != item.extraction_artifact_sha256:
            mismatches.append("extraction hash")
        if mismatches:
            raise VisualAdjudicationArtifactMismatchError(
                "visual artifact identity mismatch: " + ", ".join(mismatches)
            )
        return artifact, artifact_path, artifact_hash

    def _relative_private_path(self, path: Path) -> str:
        resolved = path.resolve()
        if not resolved.is_relative_to(self.private_root):
            raise VisualAdjudicationArtifactMismatchError(f"path escapes private root: {resolved}")
        return resolved.relative_to(self.private_root).as_posix()

    @staticmethod
    def _effective_review(
        queue_item_id: str,
        artifact_sha256: str,
        events: tuple[VisualAdjudicationEvent, ...],
    ) -> EffectiveVisualReview:
        history = [event for event in events if event.queue_item_id == queue_item_id]
        decisive = [event for event in history if event.action in _DECISIVE_ACTIONS]
        valid = [event for event in decisive if event.artifact_sha256 == artifact_sha256]
        stale_count = len(decisive) - len(valid)

        if valid:
            current = valid[-1]
            state = _ACTION_TO_STATE[current.action]
        elif decisive:
            current = None
            state = EffectiveVisualReviewState.STALE
        else:
            current = None
            state = EffectiveVisualReviewState.UNREVIEWED

        return EffectiveVisualReview(
            queue_item_id=queue_item_id,
            artifact_sha256=artifact_sha256,
            state=state,
            current_event=current,
            history_count=len(history),
            stale_decision_count=stale_count,
        )
