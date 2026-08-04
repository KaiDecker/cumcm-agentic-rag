"""Promote only current, fingerprint-bound approved visual page evidence."""

from __future__ import annotations

from pathlib import Path

from cumcm_agent.ingestion.extraction_store import JsonPdfExtractionStore
from cumcm_agent.ingestion.hashing import sha256_file
from cumcm_agent.ingestion.visual_adjudication_schemas import (
    EffectiveVisualReviewState,
    VisualAdjudicationAction,
)
from cumcm_agent.ingestion.visual_adjudication_service import (
    VisualAdjudicationService,
)
from cumcm_agent.ingestion.visual_enhancement_schemas import VisualPageContent
from cumcm_agent.ingestion.visual_enhancement_store import JsonVisualEnhancementStore
from cumcm_agent.ingestion.visual_promotion_exceptions import (
    VisualPromotionIneligibleError,
)
from cumcm_agent.ingestion.visual_promotion_schemas import (
    ApprovedVisualPagePromotion,
    VisualPromotionCandidate,
    VisualPromotionRunSummary,
    build_visual_promotion_id,
    sha256_text,
)
from cumcm_agent.ingestion.visual_promotion_store import JsonVisualPromotionStore
from cumcm_agent.ingestion.visual_review_schemas import (
    VisualReviewQueueItem,
    VisualReviewStatus,
)
from cumcm_agent.ingestion.visual_review_store import JsonVisualReviewQueueStore

MAX_SELECTED_PAGES = 100


def build_promoted_markdown(result: VisualPageContent) -> str:
    """Build deterministic downstream text without inventing page content."""

    if result.transcription_markdown:
        return result.transcription_markdown

    sections: list[str] = []
    if result.latex_blocks:
        formulas = "\n\n".join(f"$$\n{value}\n$$" for value in result.latex_blocks)
        sections.append(f"## 公式\n\n{formulas}")
    if result.table_markdown:
        sections.append("## 表格\n\n" + "\n\n".join(result.table_markdown))
    if result.code_blocks:
        code = "\n\n".join(f"```text\n{value}\n```" for value in result.code_blocks)
        sections.append(f"## 代码\n\n{code}")
    if not sections:
        sections.append(result.visual_summary)
    return "\n\n".join(sections).strip()


class ApprovedVisualPromotionService:
    """Create current promoted-page artifacts without modifying source evidence."""

    def __init__(
        self,
        private_root: Path,
        *,
        queue_store: JsonVisualReviewQueueStore | None = None,
        visual_store: JsonVisualEnhancementStore | None = None,
        extraction_store: JsonPdfExtractionStore | None = None,
        adjudication_service: VisualAdjudicationService | None = None,
        promotion_store: JsonVisualPromotionStore | None = None,
    ) -> None:
        self.private_root = private_root.resolve()
        self.queue_store = queue_store or JsonVisualReviewQueueStore(self.private_root)
        self.visual_store = visual_store or JsonVisualEnhancementStore(self.private_root)
        self.extraction_store = extraction_store or JsonPdfExtractionStore(self.private_root)
        self.adjudication_service = adjudication_service or VisualAdjudicationService(
            self.private_root,
            queue_store=self.queue_store,
            artifact_store=self.visual_store,
            extraction_store=self.extraction_store,
        )
        self.promotion_store = promotion_store or JsonVisualPromotionStore(self.private_root)

    def run(
        self,
        *,
        queue_item_ids: set[str] | None = None,
        document_ids: set[str] | None = None,
        max_pages: int = 25,
        execute: bool = False,
    ) -> VisualPromotionRunSummary:
        """Plan or persist a deterministic bounded set of approved pages."""

        if not 1 <= max_pages <= MAX_SELECTED_PAGES:
            raise ValueError(f"max_pages must be between 1 and {MAX_SELECTED_PAGES}")

        selected = [
            item
            for item in self.queue_store.load()
            if item.status is VisualReviewStatus.APPROVED
            and (queue_item_ids is None or item.queue_item_id in queue_item_ids)
            and (document_ids is None or item.document_id in document_ids)
        ]
        selected.sort(key=lambda item: item.queue_item_id)
        selected = selected[:max_pages]

        candidates: list[VisualPromotionCandidate] = []
        failures: list[str] = []
        promoted = replaced = reused = 0

        for item in selected:
            try:
                artifact = self._build_promotion(item)
                output_path = self.promotion_store.artifact_path(
                    item.document_id,
                    item.page_number,
                )
                candidate = VisualPromotionCandidate(
                    queue_item_id=item.queue_item_id,
                    document_id=item.document_id,
                    page_number=item.page_number,
                    provider=artifact.provider,
                    model=artifact.model,
                    visual_artifact_sha256=artifact.visual_artifact_sha256,
                    approval_event_id=artifact.approval_event_id,
                    output_private_path=self._relative_private_path(output_path),
                )
                candidates.append(candidate)

                if not execute:
                    continue

                if self.promotion_store.exists(item.document_id, item.page_number):
                    existing = self.promotion_store.get(
                        item.document_id,
                        item.page_number,
                    )
                    if existing.promotion_id == artifact.promotion_id:
                        reused += 1
                        continue
                    self.promotion_store.save(artifact, overwrite=True)
                    replaced += 1
                else:
                    self.promotion_store.save(artifact)
                    promoted += 1
            except Exception as exc:
                failures.append(f"{item.queue_item_id}: {type(exc).__name__}: {exc}")

        return VisualPromotionRunSummary(
            execute=execute,
            selected_count=len(selected),
            eligible_count=len(candidates),
            promoted_count=promoted,
            replaced_count=replaced,
            reused_count=reused,
            failed_count=len(failures),
            candidates=candidates,
            failure_messages=failures,
        )

    def is_current(self, artifact: ApprovedVisualPagePromotion) -> bool:
        """Return whether a stored promotion still matches current approval provenance."""

        try:
            item = next(
                row
                for row in self.queue_store.load()
                if row.queue_item_id == artifact.queue_item_id
            )
            current = self._build_promotion(item)
        except Exception:
            return False
        return current.promotion_id == artifact.promotion_id

    def _build_promotion(
        self,
        item: VisualReviewQueueItem,
    ) -> ApprovedVisualPagePromotion:
        detail = self.adjudication_service.show(item.queue_item_id, excerpt_chars=1)
        if detail.queue_status is not VisualReviewStatus.APPROVED:
            raise VisualPromotionIneligibleError("queue status is not approved")
        if detail.effective_review.state is not EffectiveVisualReviewState.APPROVED:
            raise VisualPromotionIneligibleError(
                "current visual artifact does not have an effective approval"
            )
        approval = detail.effective_review.current_event
        if approval is None or approval.action is not VisualAdjudicationAction.APPROVED:
            raise VisualPromotionIneligibleError("current approval event is missing")
        if approval.artifact_sha256 != detail.artifact_sha256:
            raise VisualPromotionIneligibleError(
                "approval fingerprint does not match the current visual artifact"
            )

        visual_path = self.visual_store.artifact_path(
            item.document_id,
            item.page_number,
        )
        visual = self.visual_store.get(item.document_id, item.page_number)
        visual_hash = sha256_file(visual_path)
        if visual_hash != detail.artifact_sha256:
            raise VisualPromotionIneligibleError("visual artifact changed during promotion")

        extraction_path = self.extraction_store.extraction_root / f"{item.document_id}.json"
        if sha256_file(extraction_path) != item.extraction_artifact_sha256:
            raise VisualPromotionIneligibleError(
                "extraction artifact changed after queue generation"
            )
        extraction = self.extraction_store.get(item.document_id)
        if item.page_number > len(extraction.pages):
            raise VisualPromotionIneligibleError(
                "approved page is missing from the extraction artifact"
            )
        page = extraction.pages[item.page_number - 1]
        if page.page_number != item.page_number:
            raise VisualPromotionIneligibleError(
                "extraction page numbering no longer matches the queue"
            )

        promoted_markdown = build_promoted_markdown(visual.result)
        promoted_hash = sha256_text(promoted_markdown)
        promotion_id = build_visual_promotion_id(
            queue_item_id=item.queue_item_id,
            extraction_artifact_sha256=item.extraction_artifact_sha256,
            visual_artifact_sha256=visual_hash,
            approval_event_id=approval.event_id,
            promoted_markdown_sha256=promoted_hash,
        )
        return ApprovedVisualPagePromotion(
            promotion_id=promotion_id,
            queue_item_id=item.queue_item_id,
            document_id=item.document_id,
            page_number=item.page_number,
            source_private_path=item.source_private_path,
            source_file_sha256=item.source_file_sha256,
            extraction_artifact_path=item.extraction_artifact_path,
            extraction_artifact_sha256=item.extraction_artifact_sha256,
            original_page_status=page.status,
            original_text=page.text,
            visual_artifact_path=self._relative_private_path(visual_path),
            visual_artifact_sha256=visual_hash,
            approval_event_id=approval.event_id,
            approved_by=approval.reviewer,
            approved_at=approval.reviewed_at,
            provider=visual.provider,
            model=visual.model,
            prompt_version=visual.prompt_version,
            page_kind=visual.result.page_kind,
            confidence=visual.result.confidence,
            promoted_markdown=promoted_markdown,
            promoted_markdown_sha256=promoted_hash,
            visual_summary=visual.result.visual_summary,
            warnings=list(visual.result.warnings),
        )

    def _relative_private_path(self, path: Path) -> str:
        resolved = path.resolve()
        if not resolved.is_relative_to(self.private_root):
            raise VisualPromotionIneligibleError(f"path escapes private root: {resolved}")
        return resolved.relative_to(self.private_root).as_posix()
