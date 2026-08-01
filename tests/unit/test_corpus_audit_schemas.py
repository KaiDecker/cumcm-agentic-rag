"""Tests for typed PDF corpus audit artifacts."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from cumcm_agent.cards.enums import EvidenceLevel
from cumcm_agent.ingestion.corpus_audit_schemas import (
    PdfCorpusAuditItem,
    PdfCorpusAuditReport,
    PdfCorpusAuditSummary,
    PdfCorpusFileInventoryItem,
    PdfCorpusIssueCode,
    PdfCorpusReadiness,
)

NOW = datetime(2026, 8, 1, tzinfo=UTC)


def make_item() -> PdfCorpusAuditItem:
    """Build one ready full-text audit item."""

    return PdfCorpusAuditItem(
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


def make_file() -> PdfCorpusFileInventoryItem:
    """Build one registered uploaded-file inventory item."""

    return PdfCorpusFileInventoryItem(
        private_path="uploads/2018/A440.pdf",
        file_sha256="a" * 64,
        file_size_bytes=100,
        registered_document_ids=["document_2018_a440"],
    )


def make_summary() -> PdfCorpusAuditSummary:
    """Build a summary matching the ready item and file."""

    return PdfCorpusAuditSummary(
        uploaded_pdf_count=1,
        registered_pdf_count=1,
        unregistered_pdf_count=0,
        missing_registered_source_count=0,
        duplicate_content_group_count=0,
        ready_count=1,
        review_count=0,
        blocked_count=0,
        documents_by_year={"2018": 1},
        documents_by_problem_code={"A": 1},
        documents_by_evidence_level={"fulltext": 1},
        issues_by_code={},
    )


def test_report_round_trips_json() -> None:
    report = PdfCorpusAuditReport(
        run_id="pdf_audit_2016_2024",
        target_year_start=2016,
        target_year_end=2024,
        generated_at=NOW,
        summary=make_summary(),
        items=[make_item()],
        files=[make_file()],
    )

    restored = PdfCorpusAuditReport.model_validate_json(report.model_dump_json())

    assert restored == report


def test_blocking_issue_requires_blocked_readiness() -> None:
    values = make_item().model_dump()
    values["issue_codes"] = [PdfCorpusIssueCode.EXTRACTION_MISSING]

    with pytest.raises(ValidationError, match="readiness=blocked"):
        PdfCorpusAuditItem.model_validate(values)


def test_review_issue_requires_review_readiness() -> None:
    values = make_item().model_dump()
    values["issue_codes"] = [PdfCorpusIssueCode.PARTIAL_TEXT]

    with pytest.raises(ValidationError, match="readiness=review"):
        PdfCorpusAuditItem.model_validate(values)


def test_extraction_metrics_must_be_complete_or_absent() -> None:
    values = make_item().model_dump()
    values["page_count"] = None

    with pytest.raises(ValidationError, match="complete or absent"):
        PdfCorpusAuditItem.model_validate(values)


def test_summary_rejects_inconsistent_readiness_counts() -> None:
    values = make_summary().model_dump()
    values["ready_count"] = 0

    with pytest.raises(ValidationError, match="readiness counts"):
        PdfCorpusAuditSummary.model_validate(values)


def test_report_requires_sorted_items_and_files() -> None:
    first_item = make_item()
    second_item = first_item.model_copy(
        update={
            "document_id": "document_2017_b001",
            "publication_year": 2017,
            "private_path": "uploads/2017/B001.pdf",
            "problem_code": "B",
            "paper_code": "B001",
        }
    )
    first_file = make_file()
    second_file = first_file.model_copy(
        update={
            "private_path": "uploads/2017/B001.pdf",
            "registered_document_ids": ["document_2017_b001"],
        }
    )
    summary = PdfCorpusAuditSummary(
        uploaded_pdf_count=2,
        registered_pdf_count=2,
        unregistered_pdf_count=0,
        missing_registered_source_count=0,
        duplicate_content_group_count=1,
        ready_count=2,
        review_count=0,
        blocked_count=0,
        documents_by_year={"2017": 1, "2018": 1},
        documents_by_problem_code={"A": 1, "B": 1},
        documents_by_evidence_level={"fulltext": 2},
        issues_by_code={},
    )

    with pytest.raises(ValidationError, match="ordered by document_id"):
        PdfCorpusAuditReport(
            run_id="pdf_audit_unsorted",
            target_year_start=2016,
            target_year_end=2024,
            generated_at=NOW,
            summary=summary,
            items=[first_item, second_item],
            files=[first_file, second_file],
        )
