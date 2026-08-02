"""Deterministic generation and merging of PDF visual-review queue items."""

from __future__ import annotations

from collections import Counter
from datetime import datetime
from pathlib import Path

from cumcm_agent.ingestion.enums import DocumentSourceType
from cumcm_agent.ingestion.extraction_schemas import (
    PdfExtractionResult,
    PdfPageExtraction,
    PdfPageStatus,
)
from cumcm_agent.ingestion.extraction_store import JsonPdfExtractionStore
from cumcm_agent.ingestion.hashing import sha256_file
from cumcm_agent.ingestion.registry import JsonDocumentRegistry
from cumcm_agent.ingestion.schemas import SourceDocument
from cumcm_agent.ingestion.visual_review_schemas import (
    VisualReviewIssueType,
    VisualReviewQueueItem,
    VisualReviewQueueSummary,
    VisualReviewResolution,
    VisualReviewStatus,
    utc_now,
)
from cumcm_agent.ingestion.visual_review_store import JsonVisualReviewQueueStore

INVALID_UNICODE_WARNING = "invalid Unicode surrogate"


class VisualReviewQueueGenerator:
    """Find page-level visual issues and merge them into a stable private queue."""

    def __init__(
        self,
        private_root: Path,
        *,
        registry: JsonDocumentRegistry | None = None,
        extraction_store: JsonPdfExtractionStore | None = None,
        queue_store: JsonVisualReviewQueueStore | None = None,
    ) -> None:
        self.private_root = private_root.resolve()
        self.registry = registry or JsonDocumentRegistry(self.private_root)
        self.extraction_store = extraction_store or JsonPdfExtractionStore(self.private_root)
        self.queue_store = queue_store or JsonVisualReviewQueueStore(self.private_root)

    def generate(
        self,
        *,
        document_ids: tuple[str, ...] | None = None,
        include_empty_pages: bool = True,
    ) -> tuple[VisualReviewQueueSummary, Path, Path]:
        """Scan selected extraction artifacts and atomically merge the queue."""

        selected = self._select_extractions(document_ids)
        selected_ids = {extraction.document_id for extraction in selected}
        existing_items = self.queue_store.load()
        existing_by_id = {item.queue_item_id: item for item in existing_items}
        output_by_id = dict(existing_by_id)

        added = 0
        refreshed = 0
        reused = 0
        resolved = 0
        current_candidate_ids: set[str] = set()
        now = utc_now()

        for extraction in selected:
            document = self.registry.get(extraction.document_id)
            self._validate_document_identity(document, extraction)
            extraction_path = self._extraction_path(extraction.document_id)
            extraction_hash = sha256_file(extraction_path)
            for page in extraction.pages:
                issues = self._page_issues(page, include_empty_pages=include_empty_pages)
                if not issues:
                    continue
                candidate = self._build_item(
                    document=document,
                    extraction_hash=extraction_hash,
                    page=page,
                    issues=issues,
                    now=now,
                )
                current_candidate_ids.add(candidate.queue_item_id)
                existing = existing_by_id.get(candidate.queue_item_id)
                if existing is None:
                    output_by_id[candidate.queue_item_id] = candidate
                    added += 1
                elif self._same_detection(existing, candidate):
                    output_by_id[candidate.queue_item_id] = existing
                    reused += 1
                else:
                    output_by_id[candidate.queue_item_id] = candidate.model_copy(
                        update={"created_at": existing.created_at}
                    )
                    refreshed += 1

        for existing in existing_items:
            if existing.document_id not in selected_ids:
                continue
            if existing.queue_item_id in current_candidate_ids:
                continue
            if existing.status is VisualReviewStatus.RESOLVED:
                continue
            output_by_id[existing.queue_item_id] = existing.model_copy(
                update={
                    "status": VisualReviewStatus.RESOLVED,
                    "resolution": VisualReviewResolution(
                        reason="issue_no_longer_detected",
                        notes=["The current extraction no longer matches a queue rule."],
                        resolved_at=now,
                    ),
                    "updated_at": now,
                }
            )
            resolved += 1

        items = tuple(sorted(output_by_id.values(), key=lambda item: item.queue_item_id))
        jsonl_path, csv_path = self.queue_store.save(items)
        active_items = tuple(
            item for item in items if item.status is not VisualReviewStatus.RESOLVED
        )
        status_counts = Counter(item.status.value for item in items)
        issue_counts = Counter(issue.value for item in active_items for issue in item.issue_types)
        summary = VisualReviewQueueSummary(
            selected_document_count=len(selected),
            active_candidate_count=len(active_items),
            queue_item_count=len(items),
            added_count=added,
            refreshed_count=refreshed,
            reused_count=reused,
            resolved_count=resolved,
            status_counts=dict(status_counts),
            issue_counts=dict(issue_counts),
        )
        return summary, jsonl_path, csv_path

    def _select_extractions(
        self,
        document_ids: tuple[str, ...] | None,
    ) -> tuple[PdfExtractionResult, ...]:
        """Load all extraction artifacts or an explicit deterministic subset."""

        if document_ids is None:
            return self.extraction_store.list_results()
        return tuple(
            self.extraction_store.get(document_id) for document_id in sorted(set(document_ids))
        )

    def _extraction_path(self, document_id: str) -> Path:
        """Return the validated path used by the extraction store."""

        return self.extraction_store.extraction_root / f"{document_id}.json"

    @staticmethod
    def _validate_document_identity(
        document: SourceDocument,
        extraction: PdfExtractionResult,
    ) -> None:
        """Require one registered PDF matching the extraction source hash."""

        if document.source_type is not DocumentSourceType.UPLOADED_PDF:
            raise ValueError(f"visual review requires an uploaded PDF: {document.document_id}")
        if document.private_path is None or document.file_sha256 is None:
            raise ValueError(f"registered PDF is incomplete: {document.document_id}")
        if document.file_sha256 != extraction.source_file_sha256:
            raise ValueError(f"extraction source hash mismatch: {document.document_id}")

    @staticmethod
    def _page_issues(
        page: PdfPageExtraction,
        *,
        include_empty_pages: bool,
    ) -> list[VisualReviewIssueType]:
        """Translate extraction diagnostics into sorted queue reasons."""

        issues: set[VisualReviewIssueType] = set()
        status_issue = {
            PdfPageStatus.SPARSE_TEXT: VisualReviewIssueType.SPARSE_TEXT,
            PdfPageStatus.IMAGE_ONLY: VisualReviewIssueType.IMAGE_ONLY,
            PdfPageStatus.EMPTY: VisualReviewIssueType.EMPTY_PAGE,
            PdfPageStatus.ERROR: VisualReviewIssueType.EXTRACTION_ERROR,
        }.get(page.status)
        if status_issue is not None and (
            status_issue is not VisualReviewIssueType.EMPTY_PAGE or include_empty_pages
        ):
            issues.add(status_issue)
        if any(INVALID_UNICODE_WARNING in warning for warning in page.warnings):
            issues.add(VisualReviewIssueType.INVALID_UNICODE)
        return sorted(issues, key=lambda issue: issue.value)

    @staticmethod
    def _build_item(
        *,
        document: SourceDocument,
        extraction_hash: str,
        page: PdfPageExtraction,
        issues: list[VisualReviewIssueType],
        now: datetime,
    ) -> VisualReviewQueueItem:
        """Create one pending or automatically skipped queue item."""

        if document.private_path is None or document.file_sha256 is None:
            raise ValueError(f"registered PDF is incomplete: {document.document_id}")
        only_empty = issues == [VisualReviewIssueType.EMPTY_PAGE]
        status = VisualReviewStatus.SKIPPED if only_empty else VisualReviewStatus.PENDING
        resolution = (
            VisualReviewResolution(
                reason="blank_page_no_visual_content",
                notes=["Empty pages are recorded but do not require an API call."],
                resolved_at=now,
            )
            if only_empty
            else None
        )
        return VisualReviewQueueItem(
            queue_item_id=f"visual_{document.document_id}_page_{page.page_number:04d}",
            document_id=document.document_id,
            page_number=page.page_number,
            publication_year=document.publication_year,
            problem_code=document.problem_code,
            paper_code=document.paper_code,
            source_private_path=document.private_path,
            source_file_sha256=document.file_sha256,
            extraction_artifact_path=(f"extracted_text/pdf/{document.document_id}.json"),
            extraction_artifact_sha256=extraction_hash,
            page_status=page.status,
            issue_types=issues,
            page_character_count=page.character_count,
            image_count=page.image_count,
            replacement_character_count=page.text.count("�"),
            page_warnings=list(page.warnings),
            status=status,
            resolution=resolution,
            created_at=now,
            updated_at=now,
        )

    @staticmethod
    def _same_detection(
        existing: VisualReviewQueueItem,
        candidate: VisualReviewQueueItem,
    ) -> bool:
        """Return whether source and extraction diagnostics are unchanged."""

        return (
            existing.source_file_sha256 == candidate.source_file_sha256
            and existing.extraction_artifact_sha256 == candidate.extraction_artifact_sha256
            and existing.page_status is candidate.page_status
            and existing.issue_types == candidate.issue_types
            and existing.page_character_count == candidate.page_character_count
            and existing.image_count == candidate.image_count
            and existing.replacement_character_count == candidate.replacement_character_count
            and existing.page_warnings == candidate.page_warnings
        )
