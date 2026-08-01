"""Tests for private paper segmentation JSON storage."""

from __future__ import annotations

from pathlib import Path

import pytest
from segmentation_test_helpers import make_extraction

from cumcm_agent.ingestion.paper_segmentation import PaperStructureSegmenter
from cumcm_agent.ingestion.segmentation_exceptions import (
    SegmentationAlreadyExistsError,
    SegmentationArtifactCorruptedError,
    SegmentationNotFoundError,
)
from cumcm_agent.ingestion.segmentation_store import JsonPaperSegmentationStore


def make_result(document_id: str = "document_2018_a001"):
    """Build one segmentation artifact for persistence tests."""

    extraction = make_extraction(["论文标题\n摘要\n正文内容。"])
    if document_id != extraction.document_id:
        extraction = extraction.model_copy(update={"document_id": document_id})
    return PaperStructureSegmenter().segment(extraction)


def test_save_load_list_and_delete(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    store = JsonPaperSegmentationStore(private_root)
    first = make_result("document_z")
    second = make_result("document_a")

    first_path = store.save(first)
    store.save(second)

    assert first_path == private_root / "segmented_text" / "pdf" / "document_z.json"
    assert first_path.read_bytes().endswith(b"\n")
    assert store.get("document_z") == first
    assert [result.document_id for result in store.list_results()] == [
        "document_a",
        "document_z",
    ]

    store.delete("document_z")
    assert store.exists("document_z") is False


def test_save_rejects_existing_artifact_without_overwrite(tmp_path: Path) -> None:
    store = JsonPaperSegmentationStore(tmp_path / "private")
    result = make_result()
    store.save(result)

    with pytest.raises(SegmentationAlreadyExistsError, match="already exists"):
        store.save(result)


def test_save_supports_explicit_overwrite(tmp_path: Path) -> None:
    store = JsonPaperSegmentationStore(tmp_path / "private")
    result = make_result()
    store.save(result)
    updated = result.model_copy(update={"warnings": ["updated"]})

    store.save(updated, overwrite=True)

    assert store.get(result.document_id).warnings == ["updated"]


def test_get_reports_missing_and_corrupted_artifacts(tmp_path: Path) -> None:
    store = JsonPaperSegmentationStore(tmp_path / "private")

    with pytest.raises(SegmentationNotFoundError):
        store.get("document_missing")

    path = store.segmentation_root / "document_broken.json"
    path.parent.mkdir(parents=True)
    path.write_text("{broken", encoding="utf-8")
    with pytest.raises(SegmentationArtifactCorruptedError, match="invalid"):
        store.get("document_broken")


def test_store_rejects_paths_outside_private_root_and_invalid_ids(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="under private_root"):
        JsonPaperSegmentationStore(
            tmp_path / "private",
            segmentation_root=tmp_path / "public",
        )

    store = JsonPaperSegmentationStore(tmp_path / "private")
    with pytest.raises(ValueError, match="invalid document_id"):
        store.get("../escape")
