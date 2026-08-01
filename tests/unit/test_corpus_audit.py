"""Tests for private PDF corpus quality auditing."""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfWriter

from cumcm_agent.cards.enums import EvidenceLevel
from cumcm_agent.ingestion.corpus_audit import PdfCorpusAuditService
from cumcm_agent.ingestion.corpus_audit_schemas import (
    PdfCorpusIssueCode,
    PdfCorpusReadiness,
)
from cumcm_agent.ingestion.extraction_schemas import (
    PdfExtractionMetrics,
    PdfExtractionPolicy,
    PdfExtractionResult,
    PdfPageExtraction,
    PdfPageStatus,
)
from cumcm_agent.ingestion.extraction_store import JsonPdfExtractionStore
from cumcm_agent.ingestion.registry import JsonDocumentRegistry


def write_pdf(path: Path) -> None:
    """Write a deterministic one-page PDF for inventory tests."""

    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as output:
        writer.write(output)


def register_pdf(
    private_root: Path,
    *,
    year: int = 2018,
    problem_code: str = "A",
    paper_code: str = "A440",
) -> tuple[JsonDocumentRegistry, str]:
    """Create and register one private PDF."""

    relative_path = Path("uploads") / str(year) / f"{paper_code}.pdf"
    write_pdf(private_root / relative_path)
    registry = JsonDocumentRegistry(private_root)
    document_id = f"document_{year}_{paper_code.lower()}"
    registry.register_pdf(
        document_id=document_id,
        file_path=relative_path,
        publication_year=year,
        contest_name="CUMCM",
        problem_code=problem_code,
        paper_code=paper_code,
    )
    return registry, document_id


def save_extraction(
    private_root: Path,
    document_id: str,
    *,
    evidence_level: EvidenceLevel = EvidenceLevel.FULLTEXT,
    status: PdfPageStatus = PdfPageStatus.TEXT,
    text: str = "modeling evidence",
    warnings: list[str] | None = None,
) -> None:
    """Persist one extraction artifact matching the registered file."""

    registry = JsonDocumentRegistry(private_root)
    document = registry.get(document_id)
    has_text = status in {PdfPageStatus.TEXT, PdfPageStatus.SPARSE_TEXT}
    page_text = text if has_text else ""
    image_count = 1 if status is PdfPageStatus.IMAGE_ONLY else 0
    page = PdfPageExtraction(
        page_number=1,
        status=status,
        text=page_text,
        character_count=len(page_text),
        image_count=image_count,
    )
    metrics = PdfExtractionMetrics(
        page_count=1,
        text_page_count=int(status is PdfPageStatus.TEXT),
        sparse_text_page_count=int(status is PdfPageStatus.SPARSE_TEXT),
        image_only_page_count=int(status is PdfPageStatus.IMAGE_ONLY),
        empty_page_count=int(status is PdfPageStatus.EMPTY),
        error_page_count=int(status is PdfPageStatus.ERROR),
        total_characters=len(page_text),
        readable_page_ratio=float(has_text),
    )
    result = PdfExtractionResult(
        document_id=document_id,
        source_file_sha256=document.file_sha256 or "",
        parser_version="6.14.2",
        evidence_level=evidence_level,
        policy=PdfExtractionPolicy(
            min_text_characters_per_page=1,
            fulltext_min_page_coverage=1.0,
            fulltext_min_total_characters=1,
        ),
        metrics=metrics,
        pages=[page],
        warnings=warnings or [],
    )
    JsonPdfExtractionStore(private_root).save(result)


def test_ready_fulltext_document_and_summary(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    _, document_id = register_pdf(private_root)
    save_extraction(private_root, document_id)

    report = PdfCorpusAuditService(private_root).audit(run_id="pdf_audit_ready")

    assert report.summary.uploaded_pdf_count == 1
    assert report.summary.registered_pdf_count == 1
    assert report.summary.ready_count == 1
    assert report.summary.documents_by_year == {"2018": 1}
    assert report.summary.documents_by_problem_code == {"A": 1}
    assert report.items[0].readiness is PdfCorpusReadiness.READY
    assert report.items[0].issue_codes == []


def test_unregistered_upload_is_reported(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    write_pdf(private_root / "uploads" / "2019" / "B001.pdf")

    report = PdfCorpusAuditService(private_root).audit(run_id="pdf_audit_orphan")

    assert report.summary.uploaded_pdf_count == 1
    assert report.summary.registered_pdf_count == 0
    assert report.summary.unregistered_pdf_count == 1
    assert report.files[0].registered_document_ids == []


def test_missing_extraction_blocks_document(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    register_pdf(private_root)

    report = PdfCorpusAuditService(private_root).audit(run_id="pdf_audit_missing")
    item = report.items[0]

    assert item.readiness is PdfCorpusReadiness.BLOCKED
    assert PdfCorpusIssueCode.EXTRACTION_MISSING in item.issue_codes
    assert item.page_count is None


def test_changed_source_hash_and_size_are_blocking(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    _, document_id = register_pdf(private_root)
    save_extraction(private_root, document_id)
    source = private_root / "uploads" / "2018" / "A440.pdf"
    source.write_bytes(source.read_bytes() + b"changed")

    report = PdfCorpusAuditService(private_root).audit(run_id="pdf_audit_changed")
    item = report.items[0]

    assert item.readiness is PdfCorpusReadiness.BLOCKED
    assert PdfCorpusIssueCode.SOURCE_HASH_MISMATCH in item.issue_codes
    assert PdfCorpusIssueCode.SOURCE_SIZE_MISMATCH in item.issue_codes


def test_partial_text_requires_review(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    _, document_id = register_pdf(private_root)
    save_extraction(
        private_root,
        document_id,
        evidence_level=EvidenceLevel.PARTIAL_TEXT,
        status=PdfPageStatus.SPARSE_TEXT,
        warnings=["PDF text extraction is incomplete or sparse"],
    )

    report = PdfCorpusAuditService(private_root).audit(run_id="pdf_audit_partial")
    item = report.items[0]

    assert item.readiness is PdfCorpusReadiness.REVIEW
    assert item.issue_codes == [
        PdfCorpusIssueCode.PARTIAL_TEXT,
        PdfCorpusIssueCode.SPARSE_TEXT_PAGES,
        PdfCorpusIssueCode.EXTRACTION_WARNINGS,
    ]


def test_duplicate_uploaded_content_is_flagged(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    _, document_id = register_pdf(private_root)
    save_extraction(private_root, document_id)
    original = private_root / "uploads" / "2018" / "A440.pdf"
    duplicate = private_root / "uploads" / "2019" / "copy.pdf"
    duplicate.parent.mkdir(parents=True)
    duplicate.write_bytes(original.read_bytes())

    report = PdfCorpusAuditService(private_root).audit(run_id="pdf_audit_duplicates")
    item = report.items[0]

    assert report.summary.duplicate_content_group_count == 1
    assert report.summary.unregistered_pdf_count == 1
    assert PdfCorpusIssueCode.DUPLICATE_CONTENT in item.issue_codes
    assert item.readiness is PdfCorpusReadiness.REVIEW
    assert item.duplicate_private_paths == ["uploads/2019/copy.pdf"]


def test_outside_target_year_is_blocked(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    _, document_id = register_pdf(
        private_root,
        year=2025,
        problem_code="A",
        paper_code="A001",
    )
    save_extraction(private_root, document_id)

    report = PdfCorpusAuditService(private_root).audit(run_id="pdf_audit_years")

    assert report.items[0].readiness is PdfCorpusReadiness.BLOCKED
    assert PdfCorpusIssueCode.OUTSIDE_TARGET_YEARS in report.items[0].issue_codes


def test_web_registry_documents_are_outside_pdf_audit(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    registry = JsonDocumentRegistry(private_root)
    registry.register_url(
        document_id="document_2025_a001",
        source_url="https://example.com/paper",
        publication_year=2025,
    )

    report = PdfCorpusAuditService(private_root).audit(run_id="pdf_audit_pdf_only")

    assert report.summary.registered_pdf_count == 0
    assert report.items == []
