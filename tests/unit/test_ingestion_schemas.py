"""Tests for source-document ingestion schemas."""

from __future__ import annotations

from datetime import datetime

import pytest
from pydantic import ValidationError

from cumcm_agent.ingestion import (
    DocumentImportRecord,
    DocumentSourceType,
    SourceDocument,
    normalize_http_url,
    normalize_private_path,
)


def make_pdf_document(**overrides: object) -> SourceDocument:
    values: dict[str, object] = {
        "document_id": "document_2018_b217",
        "source_type": DocumentSourceType.UPLOADED_PDF,
        "publication_year": 2018,
        "contest_name": "CUMCM",
        "problem_code": "B",
        "paper_code": "B217",
        "original_filename": "B217.pdf",
        "private_path": "uploads/2018/B217.pdf",
        "file_sha256": "A" * 64,
        "file_size_bytes": 128,
        "media_type": "application/pdf",
    }
    values.update(overrides)
    return SourceDocument.model_validate(values)


def test_pdf_document_normalizes_hash_and_path() -> None:
    document = make_pdf_document(private_path=r"uploads\2018\B217.pdf")

    assert document.private_path == "uploads/2018/B217.pdf"
    assert document.file_sha256 == "a" * 64
    assert isinstance(document.registered_at, datetime)
    assert document.registered_at.tzinfo is not None


def test_web_document_normalizes_url() -> None:
    document = SourceDocument(
        document_id="document_2025_a001",
        source_type=DocumentSourceType.WEB_PAGE,
        publication_year=2025,
        source_url="HTTPS://Example.COM:443/paper/?b=2&a=1#results",
    )

    assert document.source_url == "https://example.com/paper?a=1&b=2"


def test_url_normalization_rejects_credentials() -> None:
    with pytest.raises(ValueError, match="credentials"):
        normalize_http_url("https://user:secret@example.com/paper")


def test_private_path_rejects_parent_traversal() -> None:
    with pytest.raises(ValueError, match="parent"):
        normalize_private_path("uploads/../outside.pdf")


def test_private_path_rejects_absolute_path() -> None:
    with pytest.raises(ValueError, match="relative"):
        normalize_private_path("C:/private/B217.pdf")


def test_private_path_requires_uploads_directory() -> None:
    with pytest.raises(ValueError, match="uploads"):
        normalize_private_path("documents/2018/B217.pdf")


def test_pdf_document_requires_file_metadata() -> None:
    with pytest.raises(ValidationError, match="uploaded_pdf documents require"):
        SourceDocument(
            document_id="document_missing_pdf_fields",
            source_type=DocumentSourceType.UPLOADED_PDF,
            publication_year=2018,
        )


def test_web_document_rejects_pdf_fields() -> None:
    with pytest.raises(ValidationError, match="cannot contain PDF file fields"):
        SourceDocument(
            document_id="document_mixed_source",
            source_type=DocumentSourceType.WEB_PAGE,
            publication_year=2025,
            source_url="https://example.com/paper",
            original_filename="paper.pdf",
        )


def test_import_record_generates_competition_document_id() -> None:
    record = DocumentImportRecord(
        publication_year=2018,
        problem_code="B",
        paper_code="B217",
        pdf_path="uploads/2018/B217.pdf",
    )

    assert record.resolved_document_id == "document_2018_b217"
    assert record.source_type is DocumentSourceType.UPLOADED_PDF


def test_import_record_requires_exactly_one_source() -> None:
    with pytest.raises(ValidationError, match="exactly one"):
        DocumentImportRecord(
            publication_year=2025,
            paper_code="A001",
            pdf_path="uploads/2025/A001.pdf",
            source_url="https://example.com/A001",
        )
