"""Tests for private PDF corpus audit JSON and CSV storage."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from cumcm_agent.cards.enums import EvidenceLevel
from cumcm_agent.ingestion.corpus_audit_schemas import (
    PdfCorpusAuditItem,
    PdfCorpusAuditReport,
    PdfCorpusAuditSummary,
    PdfCorpusFileInventoryItem,
    PdfCorpusReadiness,
)
from cumcm_agent.ingestion.corpus_audit_store import (
    JsonPdfCorpusAuditStore,
    PdfCorpusAuditCorruptedError,
    PdfCorpusAuditNotFoundError,
)

NOW = datetime(2026, 8, 1, tzinfo=UTC)


def make_report(*, include_unregistered: bool = False) -> PdfCorpusAuditReport:
    """Build one valid report for persistence tests."""

    item = PdfCorpusAuditItem(
        document_id="document_2018_a440",
        publication_year=2018,
        problem_code="A",
        paper_code="A440",
        private_path="uploads/2018/A440.pdf",
        registered_file_sha256="a" * 64,
        current_file_sha256="a" * 64,
        registered_file_size_bytes=100,
        current_file_size_bytes=100,
        readiness=PdfCorpusReadiness.READY,
        evidence_level=EvidenceLevel.FULLTEXT,
        page_count=31,
        total_characters=22116,
        readable_page_ratio=1.0,
        sparse_text_page_count=0,
        image_only_page_count=0,
        empty_page_count=0,
        error_page_count=0,
        extraction_warning_count=0,
    )
    files = [
        PdfCorpusFileInventoryItem(
            private_path="uploads/2018/A440.pdf",
            file_sha256="a" * 64,
            file_size_bytes=100,
            registered_document_ids=["document_2018_a440"],
        )
    ]
    if include_unregistered:
        files.append(
            PdfCorpusFileInventoryItem(
                private_path="uploads/2019/B001.pdf",
                file_sha256="b" * 64,
                file_size_bytes=200,
            )
        )

    return PdfCorpusAuditReport(
        run_id="pdf_audit_acceptance",
        target_year_start=2016,
        target_year_end=2024,
        generated_at=NOW,
        summary=PdfCorpusAuditSummary(
            uploaded_pdf_count=len(files),
            registered_pdf_count=1,
            unregistered_pdf_count=int(include_unregistered),
            missing_registered_source_count=0,
            duplicate_content_group_count=0,
            ready_count=1,
            review_count=0,
            blocked_count=0,
            documents_by_year={"2018": 1},
            documents_by_problem_code={"A": 1},
            documents_by_evidence_level={"fulltext": 1},
            issues_by_code={},
        ),
        items=[item],
        files=files,
    )


def test_store_round_trip_and_csv_rows(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    store = JsonPdfCorpusAuditStore(private_root)
    report = make_report(include_unregistered=True)

    json_path, csv_path = store.save(report)

    assert json_path == private_root / "corpus_audits" / "pdf" / "pdf_audit_acceptance.json"
    assert csv_path == private_root / "corpus_audits" / "pdf" / "pdf_audit_acceptance.csv"
    assert store.get(report.run_id) == report
    csv_text = csv_path.read_text(encoding="utf-8-sig")
    assert "record_kind,document_id" in csv_text
    assert "registered,document_2018_a440" in csv_text
    assert "unregistered,," in csv_text


def test_store_rejects_existing_report_without_overwrite(tmp_path: Path) -> None:
    store = JsonPdfCorpusAuditStore(tmp_path / "private")
    report = make_report()
    store.save(report)

    with pytest.raises(FileExistsError, match="already exists"):
        store.save(report)


def test_store_rejects_root_outside_private(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="under private_root"):
        JsonPdfCorpusAuditStore(
            tmp_path / "private",
            audit_root=tmp_path / "public",
        )


def test_store_rejects_invalid_run_id(tmp_path: Path) -> None:
    store = JsonPdfCorpusAuditStore(tmp_path / "private")

    with pytest.raises(ValueError, match="invalid run_id"):
        store.get("../escape")


def test_store_reports_missing_and_corrupted_json(tmp_path: Path) -> None:
    store = JsonPdfCorpusAuditStore(tmp_path / "private")

    with pytest.raises(PdfCorpusAuditNotFoundError):
        store.get("pdf_audit_missing")

    path = store.audit_root / "pdf_audit_broken.json"
    path.parent.mkdir(parents=True)
    path.write_text("{not-json", encoding="utf-8")

    with pytest.raises(PdfCorpusAuditCorruptedError, match="invalid"):
        store.get("pdf_audit_broken")
