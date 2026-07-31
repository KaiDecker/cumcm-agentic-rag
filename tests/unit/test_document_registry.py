"""Tests for the JSON-backed private source-document registry."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from cumcm_agent.ingestion import (
    DocumentAlreadyExistsError,
    DocumentCorruptedError,
    DocumentNotFoundError,
    DuplicateDocumentError,
    DuplicateField,
    InvalidPrivatePathError,
    JsonDocumentRegistry,
)


def create_pdf(private_root: Path, relative_path: str, content: bytes) -> Path:
    path = private_root / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def test_register_pdf_persists_and_loads_metadata(tmp_path: Path) -> None:
    private_root = tmp_path / "data" / "private"
    pdf_path = create_pdf(
        private_root,
        "uploads/2018/B217.pdf",
        b"%PDF-1.7\nB217\n",
    )
    registry = JsonDocumentRegistry(private_root)

    registered = registry.register_pdf(
        document_id="document_2018_b217",
        file_path=pdf_path,
        publication_year=2018,
        contest_name="CUMCM",
        problem_code="B",
        paper_code="B217",
    )
    restored = registry.get("document_2018_b217")

    assert restored == registered
    assert restored.private_path == "uploads/2018/B217.pdf"
    assert registry.count() == 1
    assert registry.exists("document_2018_b217") is True


def test_register_pdf_accepts_private_relative_path(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    create_pdf(private_root, "uploads/2019/A001.pdf", b"%PDF-A001")
    registry = JsonDocumentRegistry(private_root)

    document = registry.register_pdf(
        document_id="document_2019_a001",
        file_path=Path("uploads/2019/A001.pdf"),
        publication_year=2019,
    )

    assert document.original_filename == "A001.pdf"


def test_register_pdf_rejects_file_outside_private_root(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    private_root.mkdir()
    outside = tmp_path / "outside.pdf"
    outside.write_bytes(b"%PDF-outside")
    registry = JsonDocumentRegistry(private_root)

    with pytest.raises(InvalidPrivatePathError, match="private_root"):
        registry.register_pdf(
            document_id="document_outside_pdf",
            file_path=outside,
            publication_year=2018,
        )


def test_register_pdf_requires_uploads_subdirectory(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    path = create_pdf(private_root, "other/B217.pdf", b"%PDF-other")
    registry = JsonDocumentRegistry(private_root)

    with pytest.raises(InvalidPrivatePathError, match="uploads"):
        registry.register_pdf(
            document_id="document_wrong_directory",
            file_path=path,
            publication_year=2018,
        )


def test_register_pdf_rejects_non_pdf_extension(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    path = create_pdf(private_root, "uploads/2018/B217.txt", b"not a pdf")
    registry = JsonDocumentRegistry(private_root)

    with pytest.raises(InvalidPrivatePathError, match=r"\.pdf"):
        registry.register_pdf(
            document_id="document_not_pdf",
            file_path=path,
            publication_year=2018,
        )


def test_duplicate_pdf_hash_is_rejected(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    first = create_pdf(private_root, "uploads/2018/B217.pdf", b"same PDF bytes")
    second = create_pdf(private_root, "uploads/2019/A001.pdf", b"same PDF bytes")
    registry = JsonDocumentRegistry(private_root)
    registry.register_pdf(
        document_id="document_2018_b217",
        file_path=first,
        publication_year=2018,
    )

    with pytest.raises(DuplicateDocumentError) as error:
        registry.register_pdf(
            document_id="document_2019_a001",
            file_path=second,
            publication_year=2019,
        )

    assert error.value.matches[0].matched_document_id == "document_2018_b217"
    assert DuplicateField.FILE_SHA256 in error.value.matches[0].matched_by


def test_normalized_duplicate_url_is_rejected(tmp_path: Path) -> None:
    registry = JsonDocumentRegistry(tmp_path / "private")
    registry.register_url(
        document_id="document_2025_a001",
        source_url="https://EXAMPLE.com/paper/?b=2&a=1#section",
        publication_year=2025,
    )

    with pytest.raises(DuplicateDocumentError) as error:
        registry.register_url(
            document_id="document_2025_a002",
            source_url="https://example.com/paper?a=1&b=2",
            publication_year=2025,
        )

    assert DuplicateField.SOURCE_URL in error.value.matches[0].matched_by


def test_existing_document_id_requires_explicit_overwrite(tmp_path: Path) -> None:
    registry = JsonDocumentRegistry(tmp_path / "private")
    document = registry.register_url(
        document_id="document_2025_a001",
        source_url="https://example.com/first",
        publication_year=2025,
    )

    with pytest.raises(DocumentAlreadyExistsError):
        registry.save(document)


def test_explicit_overwrite_replaces_document(tmp_path: Path) -> None:
    registry = JsonDocumentRegistry(tmp_path / "private")
    document = registry.register_url(
        document_id="document_2025_a001",
        source_url="https://example.com/first",
        publication_year=2025,
    )
    updated = document.model_copy(update={"title_hint": "Updated title"})

    registry.save(updated, overwrite=True)

    assert registry.get(document.document_id).title_hint == "Updated title"


def test_list_documents_is_sorted_by_document_id(tmp_path: Path) -> None:
    registry = JsonDocumentRegistry(tmp_path / "private")
    registry.register_url(
        document_id="document_2025_b001",
        source_url="https://example.com/b",
        publication_year=2025,
    )
    registry.register_url(
        document_id="document_2025_a001",
        source_url="https://example.com/a",
        publication_year=2025,
    )

    assert [item.document_id for item in registry.list_documents()] == [
        "document_2025_a001",
        "document_2025_b001",
    ]


def test_delete_removes_registry_record_but_keeps_pdf(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    pdf_path = create_pdf(private_root, "uploads/2018/B217.pdf", b"%PDF-delete")
    registry = JsonDocumentRegistry(private_root)
    registry.register_pdf(
        document_id="document_2018_b217",
        file_path=pdf_path,
        publication_year=2018,
    )

    registry.delete("document_2018_b217")

    assert pdf_path.exists()
    assert registry.exists("document_2018_b217") is False
    with pytest.raises(DocumentNotFoundError):
        registry.get("document_2018_b217")


def test_corrupted_registry_json_is_reported(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    registry = JsonDocumentRegistry(private_root)
    registry_path = private_root / "registry" / "documents"
    registry_path.mkdir(parents=True)
    (registry_path / "document_broken.json").write_text(
        json.dumps({"document_id": "document_broken"}),
        encoding="utf-8",
    )

    with pytest.raises(DocumentCorruptedError):
        registry.get("document_broken")
