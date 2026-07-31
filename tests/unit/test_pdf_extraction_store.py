"""Tests for private JSON PDF extraction storage."""

from __future__ import annotations

from pathlib import Path

import pytest

from cumcm_agent.cards.enums import EvidenceLevel
from cumcm_agent.ingestion.extraction_exceptions import (
    ExtractionAlreadyExistsError,
    ExtractionArtifactCorruptedError,
    ExtractionNotFoundError,
)
from cumcm_agent.ingestion.extraction_schemas import (
    PdfExtractionMetrics,
    PdfExtractionPolicy,
    PdfExtractionResult,
    PdfPageExtraction,
    PdfPageStatus,
)
from cumcm_agent.ingestion.extraction_store import JsonPdfExtractionStore


def make_result(document_id: str = "document_2018_b217") -> PdfExtractionResult:
    page = PdfPageExtraction(
        page_number=1,
        status=PdfPageStatus.TEXT,
        text="modeling text",
        character_count=13,
    )
    return PdfExtractionResult(
        document_id=document_id,
        source_file_sha256="a" * 64,
        parser_version="5.9.0",
        evidence_level=EvidenceLevel.FULLTEXT,
        policy=PdfExtractionPolicy(
            min_text_characters_per_page=10,
            fulltext_min_page_coverage=0.8,
            fulltext_min_total_characters=10,
        ),
        metrics=PdfExtractionMetrics(
            page_count=1,
            text_page_count=1,
            sparse_text_page_count=0,
            image_only_page_count=0,
            empty_page_count=0,
            error_page_count=0,
            total_characters=13,
            readable_page_ratio=1.0,
        ),
        pages=[page],
    )


def test_save_and_load_result(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    store = JsonPdfExtractionStore(private_root)

    path = store.save(make_result())
    restored = store.get("document_2018_b217")

    assert path == private_root / "extracted_text" / "pdf" / "document_2018_b217.json"
    assert path.read_bytes().endswith(b"\n")
    assert restored == make_result().model_copy(update={"extracted_at": restored.extracted_at})


def test_save_rejects_existing_artifact(tmp_path: Path) -> None:
    store = JsonPdfExtractionStore(tmp_path / "private")
    result = make_result()
    store.save(result)

    with pytest.raises(ExtractionAlreadyExistsError, match="already exists"):
        store.save(result)


def test_save_supports_explicit_overwrite(tmp_path: Path) -> None:
    store = JsonPdfExtractionStore(tmp_path / "private")
    first = make_result()
    store.save(first)
    second = first.model_copy(update={"warnings": ["updated"]})

    store.save(second, overwrite=True)

    assert store.get(first.document_id).warnings == ["updated"]


def test_list_results_is_ordered(tmp_path: Path) -> None:
    store = JsonPdfExtractionStore(tmp_path / "private")
    store.save(make_result("document_z"))
    store.save(make_result("document_a"))

    assert [result.document_id for result in store.list_results()] == [
        "document_a",
        "document_z",
    ]


def test_delete_removes_only_artifact(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    original = private_root / "uploads" / "source.pdf"
    original.parent.mkdir(parents=True)
    original.write_bytes(b"source")
    store = JsonPdfExtractionStore(private_root)
    store.save(make_result())

    store.delete("document_2018_b217")

    assert store.exists("document_2018_b217") is False
    assert original.exists() is True


def test_get_rejects_corrupted_json(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    store = JsonPdfExtractionStore(private_root)
    path = private_root / "extracted_text" / "pdf" / "document_broken.json"
    path.parent.mkdir(parents=True)
    path.write_text("{broken", encoding="utf-8")

    with pytest.raises(ExtractionArtifactCorruptedError, match="invalid"):
        store.get("document_broken")


def test_get_and_delete_raise_for_missing_artifact(tmp_path: Path) -> None:
    store = JsonPdfExtractionStore(tmp_path / "private")

    with pytest.raises(ExtractionNotFoundError):
        store.get("document_missing")

    with pytest.raises(ExtractionNotFoundError):
        store.delete("document_missing")


def test_rejects_extraction_root_outside_private_root(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="under private_root"):
        JsonPdfExtractionStore(
            tmp_path / "private",
            extraction_root=tmp_path / "public",
        )
