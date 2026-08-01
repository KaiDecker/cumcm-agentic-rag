"""Quality audit workflow for registered and uploaded private PDF corpora."""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from uuid import uuid4

from cumcm_agent.cards.enums import EvidenceLevel
from cumcm_agent.ingestion.corpus_audit_schemas import (
    PdfCorpusAuditItem,
    PdfCorpusAuditReport,
    PdfCorpusAuditSummary,
    PdfCorpusFileInventoryItem,
    PdfCorpusIssueCode,
    PdfCorpusReadiness,
    utc_now,
)
from cumcm_agent.ingestion.enums import DocumentSourceType
from cumcm_agent.ingestion.extraction_exceptions import (
    ExtractionArtifactCorruptedError,
    ExtractionNotFoundError,
)
from cumcm_agent.ingestion.extraction_schemas import PdfExtractionResult
from cumcm_agent.ingestion.extraction_store import JsonPdfExtractionStore
from cumcm_agent.ingestion.hashing import sha256_file
from cumcm_agent.ingestion.registry import JsonDocumentRegistry
from cumcm_agent.ingestion.schemas import SourceDocument, normalize_private_path

BLOCKING_ISSUES = {
    PdfCorpusIssueCode.OUTSIDE_TARGET_YEARS,
    PdfCorpusIssueCode.SOURCE_MISSING,
    PdfCorpusIssueCode.SOURCE_HASH_MISMATCH,
    PdfCorpusIssueCode.SOURCE_SIZE_MISMATCH,
    PdfCorpusIssueCode.EXTRACTION_MISSING,
    PdfCorpusIssueCode.EXTRACTION_CORRUPTED,
    PdfCorpusIssueCode.EXTRACTION_HASH_MISMATCH,
}


class PdfCorpusAuditService:
    """Inspect physical PDF files, registry records, and extraction artifacts."""

    def __init__(
        self,
        private_root: Path,
        *,
        registry: JsonDocumentRegistry | None = None,
        extraction_store: JsonPdfExtractionStore | None = None,
    ) -> None:
        self.private_root = private_root.resolve()
        self.uploads_root = self.private_root / "uploads"
        self.registry = registry or JsonDocumentRegistry(self.private_root)
        self.extraction_store = extraction_store or JsonPdfExtractionStore(self.private_root)

    def audit(
        self,
        *,
        target_year_start: int = 2016,
        target_year_end: int = 2024,
        run_id: str | None = None,
    ) -> PdfCorpusAuditReport:
        """Build a deterministic corpus report without changing private data."""

        if target_year_end < target_year_start:
            raise ValueError("target_year_end cannot be earlier than target_year_start")

        documents = tuple(
            document
            for document in self.registry.list_documents()
            if document.source_type is DocumentSourceType.UPLOADED_PDF
        )
        file_inventory = self._inventory_uploads(documents)
        files_by_path = {item.private_path: item for item in file_inventory}

        items = tuple(
            self._audit_document(
                document,
                files_by_path=files_by_path,
                target_year_start=target_year_start,
                target_year_end=target_year_end,
            )
            for document in documents
        )
        summary = self._build_summary(items, file_inventory)

        resolved_run_id = run_id or f"pdf_audit_{uuid4().hex}"
        return PdfCorpusAuditReport(
            run_id=resolved_run_id,
            target_year_start=target_year_start,
            target_year_end=target_year_end,
            generated_at=utc_now(),
            summary=summary,
            items=list(items),
            files=list(file_inventory),
        )

    def _inventory_uploads(
        self,
        documents: tuple[SourceDocument, ...],
    ) -> tuple[PdfCorpusFileInventoryItem, ...]:
        """Hash PDFs under uploads and associate them with registry records."""

        documents_by_path: dict[str, list[str]] = defaultdict(list)
        for document in documents:
            if document.private_path is not None:
                documents_by_path[document.private_path].append(document.document_id)

        raw_files: list[tuple[str, str, int]] = []
        if self.uploads_root.exists():
            for path in sorted(self.uploads_root.rglob("*")):
                if not path.is_file() or path.suffix.casefold() != ".pdf":
                    continue
                resolved_path = path.resolve()
                if not resolved_path.is_relative_to(self.uploads_root):
                    continue
                relative_path = path.relative_to(self.private_root).as_posix()
                raw_files.append(
                    (relative_path, sha256_file(resolved_path), resolved_path.stat().st_size)
                )

        paths_by_hash: dict[str, list[str]] = defaultdict(list)
        for private_path, file_sha256, _ in raw_files:
            paths_by_hash[file_sha256].append(private_path)

        return tuple(
            PdfCorpusFileInventoryItem(
                private_path=private_path,
                file_sha256=file_sha256,
                file_size_bytes=file_size_bytes,
                registered_document_ids=sorted(documents_by_path.get(private_path, [])),
                duplicate_private_paths=sorted(
                    path for path in paths_by_hash[file_sha256] if path != private_path
                ),
            )
            for private_path, file_sha256, file_size_bytes in raw_files
        )

    def _audit_document(
        self,
        document: SourceDocument,
        *,
        files_by_path: dict[str, PdfCorpusFileInventoryItem],
        target_year_start: int,
        target_year_end: int,
    ) -> PdfCorpusAuditItem:
        """Audit one registered PDF against current source and extraction state."""

        if (
            document.private_path is None
            or document.file_sha256 is None
            or document.file_size_bytes is None
        ):
            raise ValueError(f"uploaded PDF registry record is incomplete: {document.document_id}")

        private_path = normalize_private_path(document.private_path)
        issues: list[PdfCorpusIssueCode] = []
        notes: list[str] = []

        if not target_year_start <= document.publication_year <= target_year_end:
            issues.append(PdfCorpusIssueCode.OUTSIDE_TARGET_YEARS)

        file_item = files_by_path.get(private_path)
        if file_item is None:
            issues.append(PdfCorpusIssueCode.SOURCE_MISSING)
            current_sha256 = None
            current_size = None
            duplicate_paths: list[str] = []
        else:
            current_sha256 = file_item.file_sha256
            current_size = file_item.file_size_bytes
            duplicate_paths = list(file_item.duplicate_private_paths)
            if current_sha256 != document.file_sha256:
                issues.append(PdfCorpusIssueCode.SOURCE_HASH_MISMATCH)
            if current_size != document.file_size_bytes:
                issues.append(PdfCorpusIssueCode.SOURCE_SIZE_MISMATCH)
            if duplicate_paths:
                issues.append(PdfCorpusIssueCode.DUPLICATE_CONTENT)

        extraction = self._load_extraction(document.document_id, issues, notes)
        if extraction is not None:
            if extraction.source_file_sha256 != document.file_sha256:
                issues.append(PdfCorpusIssueCode.EXTRACTION_HASH_MISMATCH)
            self._append_extraction_issues(extraction, issues)

        ordered_issues = list(dict.fromkeys(issues))
        readiness = self._classify_readiness(ordered_issues)

        evidence_level: EvidenceLevel | None = None
        page_count: int | None = None
        total_characters: int | None = None
        readable_page_ratio: float | None = None
        sparse_text_page_count: int | None = None
        image_only_page_count: int | None = None
        empty_page_count: int | None = None
        error_page_count: int | None = None
        extraction_warning_count: int | None = None

        if extraction is not None:
            evidence_level = extraction.evidence_level
            page_count = extraction.metrics.page_count
            total_characters = extraction.metrics.total_characters
            readable_page_ratio = extraction.metrics.readable_page_ratio
            sparse_text_page_count = extraction.metrics.sparse_text_page_count
            image_only_page_count = extraction.metrics.image_only_page_count
            empty_page_count = extraction.metrics.empty_page_count
            error_page_count = extraction.metrics.error_page_count
            extraction_warning_count = len(extraction.warnings) + sum(
                len(page.warnings) for page in extraction.pages
            )

        return PdfCorpusAuditItem(
            document_id=document.document_id,
            publication_year=document.publication_year,
            problem_code=document.problem_code,
            paper_code=document.paper_code,
            private_path=private_path,
            registered_file_sha256=document.file_sha256,
            current_file_sha256=current_sha256,
            registered_file_size_bytes=document.file_size_bytes,
            current_file_size_bytes=current_size,
            readiness=readiness,
            evidence_level=evidence_level,
            page_count=page_count,
            total_characters=total_characters,
            readable_page_ratio=readable_page_ratio,
            sparse_text_page_count=sparse_text_page_count,
            image_only_page_count=image_only_page_count,
            empty_page_count=empty_page_count,
            error_page_count=error_page_count,
            extraction_warning_count=extraction_warning_count,
            duplicate_private_paths=duplicate_paths,
            issue_codes=ordered_issues,
            notes=notes,
        )

    def _load_extraction(
        self,
        document_id: str,
        issues: list[PdfCorpusIssueCode],
        notes: list[str],
    ) -> PdfExtractionResult | None:
        """Load one extraction artifact and translate expected failures into issues."""

        try:
            return self.extraction_store.get(document_id)
        except ExtractionNotFoundError:
            issues.append(PdfCorpusIssueCode.EXTRACTION_MISSING)
            return None
        except ExtractionArtifactCorruptedError as exc:
            issues.append(PdfCorpusIssueCode.EXTRACTION_CORRUPTED)
            notes.append(str(exc))
            return None

    @staticmethod
    def _append_extraction_issues(
        extraction: PdfExtractionResult,
        issues: list[PdfCorpusIssueCode],
    ) -> None:
        """Translate evidence quality and page diagnostics into stable issue codes."""

        evidence_issue = {
            EvidenceLevel.PARTIAL_TEXT: PdfCorpusIssueCode.PARTIAL_TEXT,
            EvidenceLevel.IMAGE_ONLY: PdfCorpusIssueCode.IMAGE_ONLY,
            EvidenceLevel.METADATA_ONLY: PdfCorpusIssueCode.METADATA_ONLY,
        }.get(extraction.evidence_level)
        if evidence_issue is not None:
            issues.append(evidence_issue)

        metrics = extraction.metrics
        if metrics.sparse_text_page_count:
            issues.append(PdfCorpusIssueCode.SPARSE_TEXT_PAGES)
        if metrics.image_only_page_count:
            issues.append(PdfCorpusIssueCode.IMAGE_ONLY_PAGES)
        if metrics.empty_page_count:
            issues.append(PdfCorpusIssueCode.EMPTY_PAGES)
        if metrics.error_page_count:
            issues.append(PdfCorpusIssueCode.ERROR_PAGES)

        warning_count = len(extraction.warnings) + sum(
            len(page.warnings) for page in extraction.pages
        )
        if warning_count:
            issues.append(PdfCorpusIssueCode.EXTRACTION_WARNINGS)

    @staticmethod
    def _classify_readiness(
        issues: list[PdfCorpusIssueCode],
    ) -> PdfCorpusReadiness:
        """Classify readiness from stable issue severity."""

        if BLOCKING_ISSUES.intersection(issues):
            return PdfCorpusReadiness.BLOCKED
        if issues:
            return PdfCorpusReadiness.REVIEW
        return PdfCorpusReadiness.READY

    @staticmethod
    def _build_summary(
        items: tuple[PdfCorpusAuditItem, ...],
        files: tuple[PdfCorpusFileInventoryItem, ...],
    ) -> PdfCorpusAuditSummary:
        """Build deterministic corpus-level aggregates."""

        readiness_counts = Counter(item.readiness.value for item in items)
        documents_by_year = Counter(str(item.publication_year) for item in items)
        documents_by_problem_code = Counter(item.problem_code or "unknown" for item in items)
        evidence_counts = Counter(
            item.evidence_level.value if item.evidence_level is not None else "missing"
            for item in items
        )
        issue_counts = Counter(issue.value for item in items for issue in item.issue_codes)
        duplicate_hashes = {file.file_sha256 for file in files if file.duplicate_private_paths}

        return PdfCorpusAuditSummary(
            uploaded_pdf_count=len(files),
            registered_pdf_count=len(items),
            unregistered_pdf_count=sum(not file.registered_document_ids for file in files),
            missing_registered_source_count=sum(
                PdfCorpusIssueCode.SOURCE_MISSING in item.issue_codes for item in items
            ),
            duplicate_content_group_count=len(duplicate_hashes),
            ready_count=readiness_counts[PdfCorpusReadiness.READY.value],
            review_count=readiness_counts[PdfCorpusReadiness.REVIEW.value],
            blocked_count=readiness_counts[PdfCorpusReadiness.BLOCKED.value],
            documents_by_year=dict(documents_by_year),
            documents_by_problem_code=dict(documents_by_problem_code),
            documents_by_evidence_level=dict(evidence_counts),
            issues_by_code=dict(issue_counts),
        )
