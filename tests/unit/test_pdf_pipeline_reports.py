"""Tests for PDF ingestion report schemas and private storage."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from cumcm_agent.cards.enums import EvidenceLevel
from cumcm_agent.ingestion.enums import IngestionStatus
from cumcm_agent.ingestion.pipeline_report_store import (
    JsonPdfIngestionReportStore,
    PdfIngestionReportCorruptedError,
    PdfIngestionReportNotFoundError,
)
from cumcm_agent.ingestion.pipeline_schemas import (
    PdfIngestionBatchReport,
    PdfIngestionItemResult,
    PdfIngestionOutcome,
    RegistrationAction,
)

NOW = datetime(2026, 7, 31, tzinfo=UTC)


def make_success_item() -> PdfIngestionItemResult:
    """Build one valid successful item."""

    return PdfIngestionItemResult(
        document_id="document_2018_a440",
        outcome=PdfIngestionOutcome.EXTRACTED,
        registration_action=RegistrationAction.REGISTERED,
        status_before=IngestionStatus.REGISTERED,
        status_after=IngestionStatus.EXTRACTED,
        source_path="uploads/2018/A440.pdf",
        artifact_path="extracted_text/pdf/document_2018_a440.json",
        evidence_level=EvidenceLevel.FULLTEXT,
        page_count=31,
        total_characters=22116,
        warning_count=0,
    )


def make_report() -> PdfIngestionBatchReport:
    """Build one valid batch report."""

    return PdfIngestionBatchReport(
        run_id="pdf_run_2018_acceptance",
        manifest_path="imports/2018.jsonl",
        started_at=NOW,
        completed_at=NOW,
        total_count=1,
        extracted_count=1,
        reused_count=0,
        failed_count=0,
        items=[make_success_item()],
    )


def test_success_item_requires_extraction_metadata() -> None:
    with pytest.raises(ValidationError, match="successful results require"):
        PdfIngestionItemResult(
            document_id="document_2018_a440",
            outcome=PdfIngestionOutcome.EXTRACTED,
            status_after=IngestionStatus.EXTRACTED,
        )


def test_failure_item_requires_error_fields() -> None:
    with pytest.raises(ValidationError, match="error_type"):
        PdfIngestionItemResult(
            document_id="document_2018_a440",
            outcome=PdfIngestionOutcome.FAILED,
        )


def test_preflight_failure_can_leave_registry_status_unchanged() -> None:
    item = PdfIngestionItemResult(
        document_id="document_2018_a440",
        outcome=PdfIngestionOutcome.FAILED,
        status_before=IngestionStatus.ARCHIVED,
        status_after=IngestionStatus.ARCHIVED,
        error_type="ExistingDocumentConflictError",
        error_message="archived document cannot be ingested",
    )

    assert item.status_after is IngestionStatus.ARCHIVED


def test_report_rejects_inconsistent_counts() -> None:
    with pytest.raises(ValidationError, match="extracted_count"):
        PdfIngestionBatchReport(
            run_id="pdf_run_bad_counts",
            manifest_path="imports/2018.jsonl",
            started_at=NOW,
            completed_at=NOW,
            total_count=1,
            extracted_count=0,
            reused_count=1,
            failed_count=0,
            items=[make_success_item()],
        )


def test_report_store_round_trip(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    store = JsonPdfIngestionReportStore(private_root)
    report = make_report()

    path = store.save(report)

    assert path == private_root / "ingestion_reports" / "pdf" / ("pdf_run_2018_acceptance.json")
    assert store.get(report.run_id) == report
    assert store.list_reports() == (report,)


def test_report_store_rejects_root_outside_private(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="under private_root"):
        JsonPdfIngestionReportStore(
            tmp_path / "private",
            report_root=tmp_path / "public",
        )


def test_report_store_rejects_invalid_run_id(tmp_path: Path) -> None:
    store = JsonPdfIngestionReportStore(tmp_path / "private")

    with pytest.raises(ValueError, match="invalid run_id"):
        store.get("../escape")


def test_report_store_reports_missing_and_corrupted_files(tmp_path: Path) -> None:
    store = JsonPdfIngestionReportStore(tmp_path / "private")

    with pytest.raises(PdfIngestionReportNotFoundError):
        store.get("pdf_run_missing")

    path = store.report_root / "pdf_run_broken.json"
    path.parent.mkdir(parents=True)
    path.write_text("{not-json", encoding="utf-8")

    with pytest.raises(PdfIngestionReportCorruptedError, match="invalid"):
        store.get("pdf_run_broken")
