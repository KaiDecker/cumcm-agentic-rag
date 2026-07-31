"""Tests for JSONL source-import manifests."""

from __future__ import annotations

from pathlib import Path

import pytest

from cumcm_agent.ingestion import (
    DocumentImportRecord,
    ManifestValidationError,
    load_jsonl_manifest,
    write_jsonl_manifest,
)


def test_load_manifest_normalizes_pdf_and_url_records(tmp_path: Path) -> None:
    path = tmp_path / "papers.jsonl"
    path.write_text(
        "\n".join(
            (
                '{"publication_year":2018,"paper_code":"B217","pdf_path":"uploads/2018/B217.pdf"}',
                "",
                '{"document_id":"document_2025_a001",'
                '"publication_year":2025,'
                '"source_url":"HTTPS://EXAMPLE.COM/paper/#top"}',
            )
        ),
        encoding="utf-8",
    )

    records = load_jsonl_manifest(path)

    assert len(records) == 2
    assert records[0].resolved_document_id == "document_2018_b217"
    assert records[1].source_url == "https://example.com/paper"


def test_load_manifest_reports_invalid_line_number(tmp_path: Path) -> None:
    path = tmp_path / "papers.jsonl"
    path.write_text(
        '{"publication_year":2018,"paper_code":"B217",'
        '"pdf_path":"uploads/2018/B217.pdf"}\n'
        "not-json\n",
        encoding="utf-8",
    )

    with pytest.raises(ManifestValidationError, match="line 2"):
        load_jsonl_manifest(path)


def test_load_manifest_rejects_duplicate_resolved_ids(tmp_path: Path) -> None:
    path = tmp_path / "papers.jsonl"
    path.write_text(
        "\n".join(
            (
                '{"publication_year":2018,"paper_code":"B217","pdf_path":"uploads/2018/B217.pdf"}',
                '{"document_id":"document_2018_b217",'
                '"publication_year":2018,'
                '"source_url":"https://example.com/B217"}',
            )
        ),
        encoding="utf-8",
    )

    with pytest.raises(ManifestValidationError, match="duplicate document_id"):
        load_jsonl_manifest(path)


def test_write_manifest_round_trips_unicode(tmp_path: Path) -> None:
    path = tmp_path / "imports" / "papers.jsonl"
    records = (
        DocumentImportRecord(
            publication_year=2018,
            paper_code="B217",
            title_hint="动态调度模型",
            pdf_path="uploads/2018/B217.pdf",
        ),
        DocumentImportRecord(
            document_id="document_2025_a001",
            publication_year=2025,
            title_hint="2025年优秀论文",
            source_url="https://example.com/A001",
        ),
    )

    write_jsonl_manifest(records, path)

    assert load_jsonl_manifest(path) == records
    assert "动态调度模型" in path.read_text(encoding="utf-8")


def test_write_manifest_rejects_duplicate_ids(tmp_path: Path) -> None:
    records = (
        DocumentImportRecord(
            publication_year=2018,
            paper_code="B217",
            pdf_path="uploads/2018/B217.pdf",
        ),
        DocumentImportRecord(
            document_id="document_2018_b217",
            publication_year=2018,
            source_url="https://example.com/B217",
        ),
    )

    with pytest.raises(ManifestValidationError, match="duplicate document_id"):
        write_jsonl_manifest(records, tmp_path / "papers.jsonl")
