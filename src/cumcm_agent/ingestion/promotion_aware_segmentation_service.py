"""Resolve one page-text source per PDF page before deterministic segmentation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from cumcm_agent.ingestion.extraction_schemas import (
    PdfExtractionMetrics,
    PdfExtractionResult,
    PdfPageExtraction,
    PdfPageStatus,
)
from cumcm_agent.ingestion.extraction_store import JsonPdfExtractionStore
from cumcm_agent.ingestion.hashing import sha256_file
from cumcm_agent.ingestion.paper_segmentation import PaperStructureSegmenter
from cumcm_agent.ingestion.promotion_aware_segmentation_schemas import (
    PromotionAwareSegmentationInputManifest,
    SegmentationPageTextSelection,
    SegmentationPageTextSource,
    build_segmentation_input_id,
    sha256_text,
)
from cumcm_agent.ingestion.visual_promotion_schemas import (
    ApprovedVisualPagePromotion,
)
from cumcm_agent.ingestion.visual_promotion_service import (
    ApprovedVisualPromotionService,
)


class PromotionArtifact(Protocol):
    """Fields required from one stored approved visual-page promotion."""

    promotion_id: str
    document_id: str
    page_number: int
    source_file_sha256: str
    extraction_artifact_sha256: str
    original_text: str
    visual_artifact_sha256: str
    approval_event_id: str
    promoted_markdown: str
    promoted_markdown_sha256: str


class PromotionStore(Protocol):
    """Minimal promotion-store interface used by the resolver."""

    def exists(self, document_id: str, page_number: int) -> bool: ...

    def get(self, document_id: str, page_number: int) -> PromotionArtifact: ...


class PromotionValidator(Protocol):
    """Current-provenance validation for stored promotions."""

    def is_current(self, artifact: PromotionArtifact) -> bool: ...


class ApprovedVisualPromotionValidator:
    """Adapt the concrete PR19 validator to the structural resolver protocol."""

    def __init__(self, service: ApprovedVisualPromotionService) -> None:
        self.service = service

    def is_current(self, artifact: PromotionArtifact) -> bool:
        if not isinstance(artifact, ApprovedVisualPagePromotion):
            return False
        return self.service.is_current(artifact)


@dataclass(frozen=True)
class ResolvedSegmentationInput:
    """Validated runtime extraction plus its persisted source manifest."""

    extraction: PdfExtractionResult
    manifest: PromotionAwareSegmentationInputManifest


class PromotionAwareSegmentationResolver:
    """Prefer current approved visual text without modifying source extraction."""

    def __init__(
        self,
        private_root: Path,
        *,
        extraction_store: JsonPdfExtractionStore | None = None,
        promotion_store: PromotionStore | None = None,
        promotion_validator: PromotionValidator | None = None,
    ) -> None:
        self.private_root = private_root.resolve()
        self.extraction_store = extraction_store or JsonPdfExtractionStore(self.private_root)
        if promotion_store is None:
            from cumcm_agent.ingestion.visual_promotion_store import (
                JsonVisualPromotionStore,
            )

            promotion_store = JsonVisualPromotionStore(self.private_root)
        self.promotion_store = promotion_store
        if promotion_validator is None:
            service = ApprovedVisualPromotionService(
                self.private_root,
                extraction_store=self.extraction_store,
            )
            promotion_validator = ApprovedVisualPromotionValidator(service)
        self.promotion_validator = promotion_validator

    def resolve(
        self,
        extraction: PdfExtractionResult,
        *,
        use_approved_visual_promotions: bool = True,
    ) -> ResolvedSegmentationInput:
        """Resolve every page to exactly one current text source."""

        extraction_path = self.extraction_store.extraction_root / f"{extraction.document_id}.json"
        extraction_hash = sha256_file(extraction_path)
        resolved_pages: list[PdfPageExtraction] = []
        page_sources: list[SegmentationPageTextSelection] = []
        manifest_warnings: list[str] = []
        promoted_count = 0
        ignored_count = 0

        for page in extraction.pages:
            resolved_page = page
            selection_warning: str | None = None
            artifact: PromotionArtifact | None = None

            if use_approved_visual_promotions and self.promotion_store.exists(
                extraction.document_id,
                page.page_number,
            ):
                try:
                    candidate = self.promotion_store.get(
                        extraction.document_id,
                        page.page_number,
                    )
                    rejection_reason = self._promotion_rejection_reason(
                        extraction=extraction,
                        extraction_artifact_sha256=extraction_hash,
                        page=page,
                        artifact=candidate,
                    )
                    if rejection_reason is None and self.promotion_validator.is_current(candidate):
                        artifact = candidate
                    elif rejection_reason is None:
                        selection_warning = "stored promotion is stale or no longer approved"
                    else:
                        selection_warning = rejection_reason
                except Exception as exc:
                    selection_warning = (
                        f"stored promotion could not be validated: {type(exc).__name__}: {exc}"
                    )

            if artifact is not None:
                text = artifact.promoted_markdown
                page_payload = page.model_dump(mode="python")
                page_payload.update(
                    {
                        "status": PdfPageStatus.TEXT,
                        "text": text,
                        "character_count": len(text),
                        "warnings": [
                            *page.warnings,
                            f"segmentation uses approved visual promotion {artifact.promotion_id}",
                        ],
                    }
                )
                resolved_page = PdfPageExtraction.model_validate(page_payload)
                page_sources.append(
                    SegmentationPageTextSelection(
                        page_number=page.page_number,
                        source=SegmentationPageTextSource.APPROVED_VISUAL_PROMOTION,
                        original_status=page.status,
                        resolved_status=resolved_page.status,
                        character_count=resolved_page.character_count,
                        content_sha256=sha256_text(resolved_page.text),
                        promotion_id=artifact.promotion_id,
                        approval_event_id=artifact.approval_event_id,
                        visual_artifact_sha256=artifact.visual_artifact_sha256,
                    )
                )
                promoted_count += 1
            else:
                selection_warnings: list[str] = []
                if selection_warning is not None:
                    ignored_count += 1
                    message = (
                        f"page {page.page_number}: ignored promotion because {selection_warning}"
                    )
                    manifest_warnings.append(message)
                    selection_warnings.append(message)
                page_sources.append(
                    SegmentationPageTextSelection(
                        page_number=page.page_number,
                        source=SegmentationPageTextSource.ORDINARY_EXTRACTION,
                        original_status=page.status,
                        resolved_status=page.status,
                        character_count=page.character_count,
                        content_sha256=sha256_text(page.text),
                        warnings=selection_warnings,
                    )
                )
            resolved_pages.append(resolved_page)

        extraction_payload = extraction.model_dump(mode="python")
        extraction_payload.update(
            {
                "pages": resolved_pages,
                "metrics": self._metrics_for_pages(resolved_pages),
                "warnings": [
                    *extraction.warnings,
                    *(
                        [
                            "promotion-aware segmentation replaced "
                            f"{promoted_count} page(s) with current approved visual text"
                        ]
                        if promoted_count
                        else []
                    ),
                    *manifest_warnings,
                ],
            }
        )
        resolved_extraction = PdfExtractionResult.model_validate(extraction_payload)
        resolved_hash = PaperStructureSegmenter.extraction_sha256(resolved_extraction)
        manifest_id = build_segmentation_input_id(
            document_id=extraction.document_id,
            extraction_artifact_sha256=extraction_hash,
            resolved_extraction_sha256=resolved_hash,
            use_approved_visual_promotions=use_approved_visual_promotions,
            page_sources=page_sources,
            warnings=manifest_warnings,
        )
        manifest = PromotionAwareSegmentationInputManifest(
            manifest_id=manifest_id,
            document_id=extraction.document_id,
            source_file_sha256=extraction.source_file_sha256,
            extraction_artifact_path=(f"extracted_text/pdf/{extraction.document_id}.json"),
            extraction_artifact_sha256=extraction_hash,
            resolved_extraction_sha256=resolved_hash,
            use_approved_visual_promotions=use_approved_visual_promotions,
            page_count=len(page_sources),
            promoted_page_count=promoted_count,
            ignored_promotion_count=ignored_count,
            page_sources=page_sources,
            warnings=manifest_warnings,
        )
        return ResolvedSegmentationInput(
            extraction=resolved_extraction,
            manifest=manifest,
        )

    def _promotion_rejection_reason(
        self,
        *,
        extraction: PdfExtractionResult,
        extraction_artifact_sha256: str,
        page: PdfPageExtraction,
        artifact: PromotionArtifact,
    ) -> str | None:
        if artifact.document_id != extraction.document_id:
            return "document identity does not match"
        if artifact.page_number != page.page_number:
            return "page identity does not match"
        if artifact.source_file_sha256 != extraction.source_file_sha256:
            return "source PDF fingerprint does not match"
        if artifact.extraction_artifact_sha256 != extraction_artifact_sha256:
            return "extraction artifact fingerprint does not match"
        if artifact.original_text != page.text:
            return "original page text no longer matches extraction"
        if sha256_text(artifact.promoted_markdown) != artifact.promoted_markdown_sha256:
            return "promoted text fingerprint does not match"
        return None

    @staticmethod
    def _metrics_for_pages(pages: list[PdfPageExtraction]) -> PdfExtractionMetrics:
        text_count = sum(page.status is PdfPageStatus.TEXT for page in pages)
        sparse_count = sum(page.status is PdfPageStatus.SPARSE_TEXT for page in pages)
        image_count = sum(page.status is PdfPageStatus.IMAGE_ONLY for page in pages)
        empty_count = sum(page.status is PdfPageStatus.EMPTY for page in pages)
        error_count = sum(page.status is PdfPageStatus.ERROR for page in pages)
        page_count = len(pages)
        return PdfExtractionMetrics(
            page_count=page_count,
            text_page_count=text_count,
            sparse_text_page_count=sparse_count,
            image_only_page_count=image_count,
            empty_page_count=empty_count,
            error_page_count=error_count,
            total_characters=sum(page.character_count for page in pages),
            readable_page_ratio=(text_count + sparse_count) / page_count,
        )
