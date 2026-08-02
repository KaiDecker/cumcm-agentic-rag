"""Tests for idempotent PDF ingestion orchestration."""

from __future__ import annotations

import json
from pathlib import Path
from typing import NoReturn

import pytest
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, StreamObject

from cumcm_agent.ingestion.enums import IngestionStatus
from cumcm_agent.ingestion.extraction_exceptions import SourceFileChangedError
from cumcm_agent.ingestion.extraction_schemas import PdfExtractionPolicy
from cumcm_agent.ingestion.pdf_extraction import PdfTextExtractor
from cumcm_agent.ingestion.pdf_pipeline import PdfIngestionService
from cumcm_agent.ingestion.pipeline_exceptions import (
    ExistingDocumentConflictError,
    RetryRequiredError,
    StaleExtractionArtifactError,
)
from cumcm_agent.ingestion.pipeline_schemas import PdfIngestionOutcome
from cumcm_agent.ingestion.schemas import DocumentImportRecord, SourceDocument


def add_text_page(writer: PdfWriter, text: str) -> None:
    """Add one extractable Helvetica text page."""

    page = writer.add_blank_page(width=612, height=792)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    font_reference = writer._add_object(font)
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_reference})}
    )
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    content = StreamObject()
    content.set_data(f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1"))
    page[NameObject("/Contents")] = writer._add_object(content)


def write_pdf(
    path: Path,
    text: str = "Useful modeling text for pipeline tests.",
) -> None:
    """Write a minimal text-layer PDF."""

    writer = PdfWriter()
    add_text_page(writer, text)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as output:
        writer.write(output)


def make_record(
    *,
    paper_code: str = "A440",
    pdf_path: str = "uploads/2018/A440.pdf",
    year: int = 2018,
) -> DocumentImportRecord:
    """Build one competition PDF manifest record."""

    return DocumentImportRecord(
        publication_year=year,
        contest_name="CUMCM",
        problem_code=paper_code[0],
        paper_code=paper_code,
        title_hint=f"Paper {paper_code}",
        pdf_path=pdf_path,
    )


def make_service(private_root: Path) -> PdfIngestionService:
    """Build a service with low thresholds for tiny test PDFs."""

    extractor = PdfTextExtractor(
        private_root,
        policy=PdfExtractionPolicy(
            min_text_characters_per_page=10,
            fulltext_min_page_coverage=0.8,
            fulltext_min_total_characters=10,
        ),
    )
    return PdfIngestionService(private_root, extractor=extractor)


def save_status(
    service: PdfIngestionService,
    document: SourceDocument,
    status: IngestionStatus,
) -> SourceDocument:
    """Persist a controlled lifecycle state for a test."""

    updated = SourceDocument.model_validate(
        document.model_copy(update={"status": status}).model_dump()
    )
    service.registry.save(updated, overwrite=True, reject_duplicates=False)
    return updated


def raise_if_called(_: SourceDocument) -> NoReturn:
    """Fail a test if extraction is unexpectedly repeated."""

    raise AssertionError("extractor should not be called")


def test_ingest_pdf_registers_extracts_and_updates_status(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    write_pdf(private_root / "uploads" / "2018" / "A440.pdf")
    service = make_service(private_root)

    result = service.ingest_pdf(make_record())

    assert result.outcome is PdfIngestionOutcome.EXTRACTED
    assert result.status_before is IngestionStatus.REGISTERED
    assert result.status_after is IngestionStatus.EXTRACTED
    assert result.page_count == 1
    assert service.registry.get(result.document_id).status is IngestionStatus.EXTRACTED
    assert service.extraction_store.exists(result.document_id)


def test_second_identical_run_reuses_matching_artifact(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    private_root = tmp_path / "private"
    write_pdf(private_root / "uploads" / "2018" / "A440.pdf")
    service = make_service(private_root)
    service.ingest_pdf(make_record())
    monkeypatch.setattr(service.extractor, "extract", raise_if_called)

    result = service.ingest_pdf(make_record())

    assert result.outcome is PdfIngestionOutcome.REUSED
    assert result.status_before is IngestionStatus.EXTRACTED


def test_same_content_path_relocation_updates_registry_and_reuses_artifact(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    private_root = tmp_path / "private"
    old_path = private_root / "uploads" / "2018" / "A440.pdf"
    new_path = private_root / "uploads" / "2018" / "A" / "(A440)高温作业服设计.pdf"
    write_pdf(old_path)
    service = make_service(private_root)
    service.ingest_pdf(make_record())
    new_path.parent.mkdir(parents=True)
    old_path.replace(new_path)
    monkeypatch.setattr(service.extractor, "extract", raise_if_called)
    relocated_record = DocumentImportRecord(
        publication_year=2018,
        contest_name="CUMCM",
        problem_code="A",
        paper_code="A440",
        title_hint="高温作业服设计",
        pdf_path="uploads/2018/A/(A440)高温作业服设计.pdf",
    )

    result = service.ingest_pdf(relocated_record)

    document = service.registry.get("document_2018_a440")
    assert result.outcome is PdfIngestionOutcome.REUSED
    assert document.private_path == relocated_record.pdf_path
    assert document.original_filename == "(A440)高温作业服设计.pdf"
    assert document.title_hint == "高温作业服设计"


def test_changed_bytes_at_relocated_path_are_rejected(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    old_path = private_root / "uploads" / "2018" / "A440.pdf"
    new_path = private_root / "uploads" / "2018" / "A" / "(A440)高温作业服设计.pdf"
    write_pdf(old_path)
    service = make_service(private_root)
    service.ingest_pdf(make_record())
    write_pdf(new_path, text="Different source content for relocation.")
    relocated_record = DocumentImportRecord(
        publication_year=2018,
        contest_name="CUMCM",
        problem_code="A",
        paper_code="A440",
        title_hint="高温作业服设计",
        pdf_path="uploads/2018/A/(A440)高温作业服设计.pdf",
    )

    with pytest.raises(ExistingDocumentConflictError, match="private_path content"):
        service.ingest_pdf(relocated_record)

    document = service.registry.get("document_2018_a440")
    assert document.private_path == "uploads/2018/A440.pdf"


def test_changed_source_is_rejected_and_marked_failed(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    pdf_path = private_root / "uploads" / "2018" / "A440.pdf"
    write_pdf(pdf_path)
    service = make_service(private_root)
    service.ingest_pdf(make_record())
    pdf_path.write_bytes(pdf_path.read_bytes() + b"changed")

    with pytest.raises(SourceFileChangedError, match="hash"):
        service.ingest_pdf(make_record())

    document = service.registry.get("document_2018_a440")
    assert document.status is IngestionStatus.FAILED
    assert any("SourceFileChangedError" in warning for warning in document.warnings)


def test_failed_document_requires_explicit_retry(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    write_pdf(private_root / "uploads" / "2018" / "A440.pdf")
    service = make_service(private_root)
    document = service.registry.register_pdf(
        document_id="document_2018_a440",
        file_path=Path("uploads/2018/A440.pdf"),
        publication_year=2018,
        contest_name="CUMCM",
        problem_code="A",
        paper_code="A440",
        title_hint="Paper A440",
    )
    save_status(service, document, IngestionStatus.FAILED)

    with pytest.raises(RetryRequiredError, match="retry_failed=True"):
        service.ingest_pdf(make_record())

    result = service.ingest_pdf(make_record(), retry_failed=True)
    assert result.outcome is PdfIngestionOutcome.EXTRACTED
    assert service.registry.get(result.document_id).status is IngestionStatus.EXTRACTED


def test_stale_artifact_requires_explicit_overwrite(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    write_pdf(private_root / "uploads" / "2018" / "A440.pdf")
    service = make_service(private_root)
    first = service.ingest_pdf(make_record())
    artifact = service.extraction_store.get(first.document_id)
    stale = artifact.model_copy(update={"source_file_sha256": "b" * 64})
    service.extraction_store.save(stale, overwrite=True)

    with pytest.raises(StaleExtractionArtifactError, match="does not match"):
        service.ingest_pdf(make_record())

    assert service.registry.get(first.document_id).status is IngestionStatus.FAILED


def test_explicit_overwrite_replaces_stale_artifact(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    write_pdf(private_root / "uploads" / "2018" / "A440.pdf")
    service = make_service(private_root)
    first = service.ingest_pdf(make_record())
    artifact = service.extraction_store.get(first.document_id)
    stale = artifact.model_copy(update={"source_file_sha256": "b" * 64})
    service.extraction_store.save(stale, overwrite=True)

    result = service.ingest_pdf(make_record(), overwrite_extraction=True)

    refreshed = service.extraction_store.get(first.document_id)
    document = service.registry.get(first.document_id)
    assert result.outcome is PdfIngestionOutcome.EXTRACTED
    assert refreshed.source_file_sha256 == document.file_sha256


def test_existing_document_metadata_conflict_is_rejected(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    write_pdf(private_root / "uploads" / "2018" / "A440.pdf")
    service = make_service(private_root)
    service.registry.register_pdf(
        document_id="document_2018_a440",
        file_path=Path("uploads/2018/A440.pdf"),
        publication_year=2017,
        contest_name="CUMCM",
        problem_code="A",
        paper_code="A440",
    )

    with pytest.raises(ExistingDocumentConflictError, match="publication_year"):
        service.ingest_pdf(make_record())


def test_archived_document_is_not_reactivated(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    write_pdf(private_root / "uploads" / "2018" / "A440.pdf")
    service = make_service(private_root)
    service.ingest_pdf(make_record())
    document = service.registry.get("document_2018_a440")
    save_status(service, document, IngestionStatus.ARCHIVED)

    with pytest.raises(ExistingDocumentConflictError, match="archived"):
        service.ingest_pdf(make_record())

    assert service.registry.get(document.document_id).status is IngestionStatus.ARCHIVED


def test_interrupted_extracting_document_resumes(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    write_pdf(private_root / "uploads" / "2018" / "A440.pdf")
    service = make_service(private_root)
    document = service.registry.register_pdf(
        document_id="document_2018_a440",
        file_path=Path("uploads/2018/A440.pdf"),
        publication_year=2018,
        contest_name="CUMCM",
        problem_code="A",
        paper_code="A440",
        title_hint="Paper A440",
    )
    save_status(service, document, IngestionStatus.EXTRACTING)

    result = service.ingest_pdf(make_record())

    assert result.status_before is IngestionStatus.EXTRACTING
    assert result.outcome is PdfIngestionOutcome.EXTRACTED


def test_matching_artifact_repairs_registered_status(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    write_pdf(private_root / "uploads" / "2018" / "A440.pdf")
    service = make_service(private_root)
    service.ingest_pdf(make_record())
    document = service.registry.get("document_2018_a440")
    save_status(service, document, IngestionStatus.REGISTERED)

    result = service.ingest_pdf(make_record())

    assert result.outcome is PdfIngestionOutcome.REUSED
    assert service.registry.get(result.document_id).status is IngestionStatus.EXTRACTED


def test_manifest_isolates_failure_and_saves_report(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    write_pdf(private_root / "uploads" / "2018" / "A440.pdf")
    manifest_path = private_root / "imports" / "2018.jsonl"
    manifest_path.parent.mkdir(parents=True)
    records = [
        make_record().model_dump(mode="json", exclude_none=True),
        make_record(
            paper_code="B225",
            pdf_path="uploads/2018/missing.pdf",
        ).model_dump(mode="json", exclude_none=True),
    ]
    manifest_path.write_text(
        "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records),
        encoding="utf-8",
    )
    service = make_service(private_root)

    report = service.ingest_manifest(
        manifest_path,
        run_id="pdf_run_2018_acceptance",
    )

    assert report.total_count == 2
    assert report.extracted_count == 1
    assert report.failed_count == 1
    assert report.items[0].outcome is PdfIngestionOutcome.EXTRACTED
    assert report.items[1].outcome is PdfIngestionOutcome.FAILED
    assert service.report_store.get(report.run_id) == report
    assert report.manifest_path == "imports/2018.jsonl"


def test_second_manifest_run_reports_reuse(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    write_pdf(private_root / "uploads" / "2018" / "A440.pdf")
    manifest_path = private_root / "imports" / "2018.jsonl"
    manifest_path.parent.mkdir(parents=True)
    manifest_path.write_text(
        json.dumps(make_record().model_dump(mode="json", exclude_none=True)) + "\n",
        encoding="utf-8",
    )
    service = make_service(private_root)
    service.ingest_manifest(manifest_path, run_id="pdf_run_first")

    report = service.ingest_manifest(manifest_path, run_id="pdf_run_second")

    assert report.reused_count == 1
    assert report.items[0].outcome is PdfIngestionOutcome.REUSED


def test_url_manifest_item_fails_without_stopping_pdf_item(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    write_pdf(private_root / "uploads" / "2018" / "A440.pdf")
    manifest_path = private_root / "imports" / "mixed.jsonl"
    manifest_path.parent.mkdir(parents=True)
    records = [
        make_record().model_dump(mode="json", exclude_none=True),
        DocumentImportRecord(
            document_id="document_2025_a001",
            publication_year=2025,
            source_url="https://example.com/paper",
        ).model_dump(mode="json", exclude_none=True),
    ]
    manifest_path.write_text(
        "".join(json.dumps(record) + "\n" for record in records),
        encoding="utf-8",
    )
    service = make_service(private_root)

    report = service.ingest_manifest(manifest_path, run_id="pdf_run_mixed")

    assert report.extracted_count == 1
    assert report.failed_count == 1
    assert report.items[1].error_type == "UnsupportedManifestSourceError"


def test_manifest_outside_private_root_is_rejected(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    outside_manifest = tmp_path / "outside.jsonl"
    outside_manifest.write_text("", encoding="utf-8")
    service = make_service(private_root)

    with pytest.raises(ValueError, match="under private_root"):
        service.ingest_manifest(outside_manifest, run_id="pdf_run_outside")
