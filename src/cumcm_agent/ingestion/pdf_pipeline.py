"""Idempotent orchestration for PDF registration, extraction, and reporting."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from uuid import uuid4

from cumcm_agent.ingestion.enums import DocumentSourceType, IngestionStatus
from cumcm_agent.ingestion.extraction_exceptions import (
    SourceFileChangedError,
    UnsupportedSourceDocumentError,
)
from cumcm_agent.ingestion.extraction_schemas import PdfExtractionResult
from cumcm_agent.ingestion.extraction_store import JsonPdfExtractionStore
from cumcm_agent.ingestion.hashing import sha256_file
from cumcm_agent.ingestion.manifest import load_jsonl_manifest
from cumcm_agent.ingestion.pdf_extraction import PdfTextExtractor
from cumcm_agent.ingestion.pipeline_exceptions import (
    ExistingDocumentConflictError,
    RetryRequiredError,
    StaleExtractionArtifactError,
    UnsupportedManifestSourceError,
)
from cumcm_agent.ingestion.pipeline_report_store import (
    JsonPdfIngestionReportStore,
)
from cumcm_agent.ingestion.pipeline_schemas import (
    PdfIngestionBatchReport,
    PdfIngestionItemResult,
    PdfIngestionOutcome,
    RegistrationAction,
    utc_now,
)
from cumcm_agent.ingestion.registry import JsonDocumentRegistry
from cumcm_agent.ingestion.schemas import (
    DocumentImportRecord,
    SourceDocument,
    normalize_private_path,
)
from cumcm_agent.ingestion.schemas import (
    utc_now as document_utc_now,
)


class PdfIngestionService:
    """Coordinate registered PDF extraction with retry and idempotency rules."""

    def __init__(
        self,
        private_root: Path,
        *,
        registry: JsonDocumentRegistry | None = None,
        extractor: PdfTextExtractor | None = None,
        extraction_store: JsonPdfExtractionStore | None = None,
        report_store: JsonPdfIngestionReportStore | None = None,
    ) -> None:
        self.private_root = private_root.resolve()
        self.registry = registry or JsonDocumentRegistry(self.private_root)
        self.extractor = extractor or PdfTextExtractor(self.private_root)
        self.extraction_store = extraction_store or JsonPdfExtractionStore(self.private_root)
        self.report_store = report_store or JsonPdfIngestionReportStore(self.private_root)

    def ingest_pdf(
        self,
        record: DocumentImportRecord,
        *,
        overwrite_extraction: bool = False,
        retry_failed: bool = False,
    ) -> PdfIngestionItemResult:
        """Register and extract one PDF manifest record.

        Expected processing failures are reflected in the registry as ``failed`` and
        then re-raised so callers can decide whether to stop or isolate the item.
        """

        if record.source_type is not DocumentSourceType.UPLOADED_PDF:
            raise UnsupportedManifestSourceError(
                "PDF ingestion requires a manifest record with pdf_path"
            )
        if record.pdf_path is None:
            raise UnsupportedManifestSourceError(
                "validated PDF manifest record is missing pdf_path"
            )

        document_id = record.resolved_document_id
        registration_action: RegistrationAction

        if self.registry.exists(document_id):
            document = self.registry.get(document_id)
            if document.status is IngestionStatus.ARCHIVED:
                raise ExistingDocumentConflictError(
                    f"archived document cannot be ingested: {document_id}"
                )
            document = self._validate_existing_document(document, record)
            registration_action = RegistrationAction.REUSED
        else:
            document = self.registry.register_pdf(
                document_id=document_id,
                file_path=Path(record.pdf_path),
                publication_year=record.publication_year,
                contest_name=record.contest_name,
                problem_code=record.problem_code,
                paper_code=record.paper_code,
                title_hint=record.title_hint,
            )
            registration_action = RegistrationAction.REGISTERED

        status_before = document.status
        if document.status is IngestionStatus.ARCHIVED:
            raise ExistingDocumentConflictError(
                f"archived document cannot be ingested: {document_id}"
            )

        try:
            reusable = self._load_reusable_extraction(document)
            if reusable is not None and not overwrite_extraction:
                repaired = self._update_document_status(
                    document,
                    IngestionStatus.EXTRACTED,
                )
                return self._success_result(
                    document=repaired,
                    status_before=status_before,
                    registration_action=registration_action,
                    extraction=reusable,
                    outcome=PdfIngestionOutcome.REUSED,
                )

            if self.extraction_store.exists(document_id) and not overwrite_extraction:
                raise StaleExtractionArtifactError(
                    f"stored extraction does not match registered source: {document_id}"
                )

            if document.status is IngestionStatus.FAILED and not retry_failed:
                raise RetryRequiredError(
                    f"failed document requires retry_failed=True: {document_id}"
                )

            extracting_document = self._update_document_status(
                document,
                IngestionStatus.EXTRACTING,
            )
            extraction = self.extractor.extract(extracting_document)
            self.extraction_store.save(
                extraction,
                overwrite=overwrite_extraction,
            )
            extracted_document = self._update_document_status(
                extracting_document,
                IngestionStatus.EXTRACTED,
            )
        except (ExistingDocumentConflictError, RetryRequiredError):
            raise
        except Exception as exc:
            self._mark_failed(document, exc)
            raise

        return self._success_result(
            document=extracted_document,
            status_before=status_before,
            registration_action=registration_action,
            extraction=extraction,
            outcome=PdfIngestionOutcome.EXTRACTED,
        )

    def ingest_manifest(
        self,
        manifest_path: Path,
        *,
        overwrite_extraction: bool = False,
        retry_failed: bool = False,
        run_id: str | None = None,
    ) -> PdfIngestionBatchReport:
        """Process a JSONL manifest while isolating individual item failures."""

        started_at = utc_now()
        portable_manifest_path = self._portable_manifest_path(manifest_path)
        records = load_jsonl_manifest(manifest_path)
        items: list[PdfIngestionItemResult] = []

        for record in records:
            try:
                item = self.ingest_pdf(
                    record,
                    overwrite_extraction=overwrite_extraction,
                    retry_failed=retry_failed,
                )
            except Exception as exc:
                item = self._failure_result(record, exc)
            items.append(item)

        completed_at = utc_now()
        report = PdfIngestionBatchReport(
            run_id=run_id or self._new_run_id(started_at),
            manifest_path=portable_manifest_path,
            started_at=started_at,
            completed_at=completed_at,
            total_count=len(items),
            extracted_count=sum(item.outcome is PdfIngestionOutcome.EXTRACTED for item in items),
            reused_count=sum(item.outcome is PdfIngestionOutcome.REUSED for item in items),
            failed_count=sum(item.outcome is PdfIngestionOutcome.FAILED for item in items),
            items=items,
        )
        self.report_store.save(report)
        return report

    def _validate_existing_document(
        self,
        document: SourceDocument,
        record: DocumentImportRecord,
    ) -> SourceDocument:
        """Validate identity and safely reconcile same-content path relocation."""

        if document.source_type is not DocumentSourceType.UPLOADED_PDF:
            raise ExistingDocumentConflictError(
                f"existing document is not an uploaded PDF: {document.document_id}"
            )

        expected = {
            "publication_year": record.publication_year,
            "contest_name": record.contest_name,
            "problem_code": record.problem_code,
            "paper_code": record.paper_code,
        }
        actual = {
            "publication_year": document.publication_year,
            "contest_name": document.contest_name,
            "problem_code": document.problem_code,
            "paper_code": document.paper_code,
        }
        conflicts = [
            name for name, expected_value in expected.items() if actual[name] != expected_value
        ]
        if conflicts:
            raise ExistingDocumentConflictError(
                f"existing document conflicts on {', '.join(conflicts)}: {document.document_id}"
            )

        if record.pdf_path is None:
            raise UnsupportedManifestSourceError(
                "validated PDF manifest record is missing pdf_path"
            )

        normalized_path = normalize_private_path(record.pdf_path)
        title_changed = record.title_hint is not None and record.title_hint != document.title_hint
        if normalized_path == document.private_path and not title_changed:
            return document

        source_path = (self.private_root / normalized_path).resolve()
        if not source_path.is_relative_to(self.private_root) or not source_path.is_file():
            raise ExistingDocumentConflictError(
                f"manifest source path does not exist under private_root: {normalized_path}"
            )
        if document.file_sha256 is None or sha256_file(source_path) != document.file_sha256:
            raise ExistingDocumentConflictError(
                f"existing document conflicts on private_path content: {document.document_id}"
            )

        updated = SourceDocument.model_validate(
            document.model_copy(
                update={
                    "private_path": normalized_path,
                    "original_filename": source_path.name,
                    "title_hint": record.title_hint or document.title_hint,
                    "file_size_bytes": source_path.stat().st_size,
                    "updated_at": document_utc_now(),
                }
            ).model_dump()
        )
        self.registry.save(updated, overwrite=True)
        return updated

    def _load_reusable_extraction(
        self,
        document: SourceDocument,
    ) -> PdfExtractionResult | None:
        """Return a matching extraction artifact, if one already exists."""

        if not self.extraction_store.exists(document.document_id):
            return None

        self._verify_current_source(document)
        extraction = self.extraction_store.get(document.document_id)
        if extraction.source_file_sha256 != document.file_sha256:
            return None
        return extraction

    def _verify_current_source(self, document: SourceDocument) -> None:
        """Require the current PDF bytes to match the registered fingerprint."""

        if document.private_path is None or document.file_sha256 is None:
            raise UnsupportedSourceDocumentError(
                "registered PDF is missing private_path or file_sha256"
            )

        normalized = normalize_private_path(document.private_path)
        source_path = (self.private_root / Path(normalized)).resolve()
        if not source_path.is_relative_to(self.private_root):
            raise UnsupportedSourceDocumentError("registered PDF path escapes the private root")
        if not source_path.is_file():
            raise UnsupportedSourceDocumentError(
                f"registered PDF file does not exist: {normalized}"
            )
        if sha256_file(source_path) != document.file_sha256:
            raise SourceFileChangedError(
                f"registered hash does not match source file: {document.document_id}"
            )

    def _update_document_status(
        self,
        document: SourceDocument,
        status: IngestionStatus,
        *,
        warning: str | None = None,
    ) -> SourceDocument:
        """Persist one status transition without changing source identity."""

        warnings = list(document.warnings)
        if warning is not None and warning not in warnings:
            warnings.append(warning)

        updated = document.model_copy(
            update={
                "status": status,
                "updated_at": document_utc_now(),
                "warnings": warnings,
            }
        )
        validated = SourceDocument.model_validate(updated.model_dump())
        self.registry.save(
            validated,
            overwrite=True,
            reject_duplicates=False,
        )
        return validated

    def _mark_failed(self, document: SourceDocument, exc: Exception) -> None:
        """Best-effort transition to failed without masking the original error."""

        warning = f"PDF ingestion failed: {type(exc).__name__}"
        try:
            self._update_document_status(
                document,
                IngestionStatus.FAILED,
                warning=warning,
            )
        except Exception:
            return

    def _success_result(
        self,
        *,
        document: SourceDocument,
        status_before: IngestionStatus,
        registration_action: RegistrationAction,
        extraction: PdfExtractionResult,
        outcome: PdfIngestionOutcome,
    ) -> PdfIngestionItemResult:
        """Build a normalized successful item result."""

        artifact_path = (
            (self.extraction_store.extraction_root / f"{document.document_id}.json")
            .relative_to(self.private_root)
            .as_posix()
        )

        return PdfIngestionItemResult(
            document_id=document.document_id,
            outcome=outcome,
            registration_action=registration_action,
            status_before=status_before,
            status_after=document.status,
            source_path=document.private_path,
            artifact_path=artifact_path,
            evidence_level=extraction.evidence_level,
            page_count=extraction.metrics.page_count,
            total_characters=extraction.metrics.total_characters,
            warning_count=len(extraction.warnings),
        )

    def _failure_result(
        self,
        record: DocumentImportRecord,
        exc: Exception,
    ) -> PdfIngestionItemResult:
        """Build a bounded failure result after one isolated manifest error."""

        document_id = record.resolved_document_id
        status_before: IngestionStatus | None = None
        status_after: IngestionStatus | None = None

        if self.registry.exists(document_id):
            document = self.registry.get(document_id)
            status_after = document.status
        return PdfIngestionItemResult(
            document_id=document_id,
            outcome=PdfIngestionOutcome.FAILED,
            registration_action=None,
            status_before=status_before,
            status_after=status_after,
            source_path=record.pdf_path,
            error_type=type(exc).__name__,
            error_message=str(exc)[:1000] or type(exc).__name__,
        )

    def _portable_manifest_path(self, manifest_path: Path) -> str:
        """Prefer a private-root-relative path for persisted reports."""

        resolved = manifest_path.resolve()
        if not resolved.is_relative_to(self.private_root):
            raise ValueError("manifest_path must be located under private_root")
        return resolved.relative_to(self.private_root).as_posix()

    @staticmethod
    def _new_run_id(started_at: datetime) -> str:
        """Create a sortable collision-resistant report identifier."""

        timestamp = started_at.strftime("%Y%m%dT%H%M%SZ").lower()
        return f"pdf_run_{timestamp}_{uuid4().hex[:8]}"
