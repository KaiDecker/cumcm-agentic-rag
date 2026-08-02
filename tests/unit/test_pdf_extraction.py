"""Tests for page-aware PDF extraction."""

from __future__ import annotations

from pathlib import Path

import pytest
from pypdf import PageObject, PdfWriter
from pypdf.generic import (
    DictionaryObject,
    NameObject,
    NumberObject,
    StreamObject,
)

from cumcm_agent.cards.enums import EvidenceLevel
from cumcm_agent.ingestion import DocumentSourceType, SourceDocument, sha256_file
from cumcm_agent.ingestion.extraction_exceptions import (
    EncryptedPdfError,
    SourceFileChangedError,
    UnreadablePdfError,
    UnsupportedSourceDocumentError,
)
from cumcm_agent.ingestion.extraction_schemas import (
    PdfExtractionPolicy,
    PdfPageStatus,
)
from cumcm_agent.ingestion.pdf_extraction import PdfTextExtractor


def add_text_page(writer: PdfWriter, text: str) -> None:
    """Add a simple Helvetica text page without test-only PDF dependencies."""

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


def add_image_page(writer: PdfWriter) -> None:
    """Add a page containing one tiny image XObject and no text."""

    page = writer.add_blank_page(width=100, height=100)
    image = StreamObject()
    image.set_data(b"\x00")
    image.update(
        {
            NameObject("/Type"): NameObject("/XObject"),
            NameObject("/Subtype"): NameObject("/Image"),
            NameObject("/Width"): NumberObject(1),
            NameObject("/Height"): NumberObject(1),
            NameObject("/ColorSpace"): NameObject("/DeviceGray"),
            NameObject("/BitsPerComponent"): NumberObject(8),
        }
    )
    image_reference = writer._add_object(image)
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/XObject"): DictionaryObject({NameObject("/Im1"): image_reference})}
    )
    content = StreamObject()
    content.set_data(b"q 100 0 0 100 0 0 cm /Im1 Do Q")
    page[NameObject("/Contents")] = writer._add_object(content)


def write_pdf(path: Path, *, page_types: tuple[str, ...], encrypted: bool = False) -> None:
    writer = PdfWriter()
    for index, page_type in enumerate(page_types, start=1):
        if page_type == "text":
            add_text_page(writer, f"Page {index} contains enough useful modeling text.")
        elif page_type == "image":
            add_image_page(writer)
        elif page_type == "empty":
            writer.add_blank_page(width=100, height=100)
        else:
            raise ValueError(f"unknown page type: {page_type}")

    if encrypted:
        writer.encrypt("secret")

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as output:
        writer.write(output)


def make_pdf_document(private_root: Path, path: Path) -> SourceDocument:
    return SourceDocument(
        document_id="document_2018_b217",
        source_type=DocumentSourceType.UPLOADED_PDF,
        publication_year=2018,
        contest_name="CUMCM",
        problem_code="B",
        paper_code="B217",
        original_filename=path.name,
        private_path=path.relative_to(private_root).as_posix(),
        file_sha256=sha256_file(path),
        file_size_bytes=path.stat().st_size,
        media_type="application/pdf",
    )


def make_extractor(private_root: Path) -> PdfTextExtractor:
    return PdfTextExtractor(
        private_root,
        policy=PdfExtractionPolicy(
            min_text_characters_per_page=10,
            fulltext_min_page_coverage=0.8,
            fulltext_min_total_characters=10,
        ),
    )


def test_extracts_text_with_page_numbers_and_provenance(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    pdf_path = private_root / "uploads" / "2018" / "B217.pdf"
    write_pdf(pdf_path, page_types=("text", "text"))
    document = make_pdf_document(private_root, pdf_path)

    result = make_extractor(private_root).extract(document)

    assert result.document_id == document.document_id
    assert result.source_file_sha256 == document.file_sha256
    assert result.parser_name == "pypdf"
    assert result.evidence_level is EvidenceLevel.FULLTEXT
    assert [page.page_number for page in result.pages] == [1, 2]
    assert all(page.status is PdfPageStatus.TEXT for page in result.pages)
    assert "useful modeling text" in result.pages[0].text


def test_replaces_invalid_unicode_surrogates_with_warnings(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    private_root = tmp_path / "private"
    pdf_path = private_root / "uploads" / "2018" / "invalid-unicode.pdf"
    write_pdf(pdf_path, page_types=("text",))
    document = make_pdf_document(private_root, pdf_path)
    monkeypatch.setattr(PageObject, "extract_text", lambda _: "model\ud800text\udfff")

    result = make_extractor(private_root).extract(document)

    assert result.pages[0].text == "model\ufffdtext\ufffd"
    assert result.pages[0].character_count == len("model\ufffdtext\ufffd")
    assert any(
        "replaced 2 invalid Unicode surrogate code point(s)" in warning
        for warning in result.pages[0].warnings
    )
    assert any(
        "1 page(s) contained invalid Unicode surrogate code points" in warning
        for warning in result.warnings
    )


def test_mixed_text_and_image_pages_are_partial_text(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    pdf_path = private_root / "uploads" / "2018" / "mixed.pdf"
    write_pdf(pdf_path, page_types=("text", "image"))
    document = make_pdf_document(private_root, pdf_path)

    result = make_extractor(private_root).extract(document)

    assert result.evidence_level is EvidenceLevel.PARTIAL_TEXT
    assert result.metrics.text_page_count == 1
    assert result.metrics.image_only_page_count == 1
    assert result.pages[1].status is PdfPageStatus.IMAGE_ONLY
    assert any("OCR was not run" in warning for warning in result.warnings)


def test_image_pdf_is_classified_as_image_only(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    pdf_path = private_root / "uploads" / "2018" / "scan.pdf"
    write_pdf(pdf_path, page_types=("image", "image"))
    document = make_pdf_document(private_root, pdf_path)

    result = make_extractor(private_root).extract(document)

    assert result.evidence_level is EvidenceLevel.IMAGE_ONLY
    assert result.metrics.image_only_page_count == 2
    assert result.metrics.total_characters == 0


def test_blank_pdf_is_metadata_only(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    pdf_path = private_root / "uploads" / "2018" / "blank.pdf"
    write_pdf(pdf_path, page_types=("empty",))
    document = make_pdf_document(private_root, pdf_path)

    result = make_extractor(private_root).extract(document)

    assert result.evidence_level is EvidenceLevel.METADATA_ONLY
    assert result.pages[0].status is PdfPageStatus.EMPTY


def test_sparse_text_is_partial_under_default_volume_threshold(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    pdf_path = private_root / "uploads" / "2018" / "short.pdf"
    write_pdf(pdf_path, page_types=("text",))
    document = make_pdf_document(private_root, pdf_path)

    result = PdfTextExtractor(private_root).extract(document)

    assert result.evidence_level is EvidenceLevel.PARTIAL_TEXT
    assert result.pages[0].status is PdfPageStatus.SPARSE_TEXT


def test_rejects_web_source_document(tmp_path: Path) -> None:
    document = SourceDocument(
        document_id="document_2025_a001",
        source_type=DocumentSourceType.WEB_PAGE,
        publication_year=2025,
        source_url="https://example.com/paper",
    )

    with pytest.raises(UnsupportedSourceDocumentError, match="uploaded_pdf"):
        PdfTextExtractor(tmp_path).extract(document)


def test_rejects_changed_source_file(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    pdf_path = private_root / "uploads" / "2018" / "changed.pdf"
    write_pdf(pdf_path, page_types=("text",))
    document = make_pdf_document(private_root, pdf_path)
    pdf_path.write_bytes(pdf_path.read_bytes() + b"changed")

    with pytest.raises(SourceFileChangedError, match="hash"):
        make_extractor(private_root).extract(document)


def test_rejects_missing_registered_file(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    pdf_path = private_root / "uploads" / "2018" / "missing.pdf"
    write_pdf(pdf_path, page_types=("text",))
    document = make_pdf_document(private_root, pdf_path)
    pdf_path.unlink()

    with pytest.raises(UnsupportedSourceDocumentError, match="does not exist"):
        make_extractor(private_root).extract(document)


def test_rejects_password_encrypted_pdf(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    pdf_path = private_root / "uploads" / "2018" / "encrypted.pdf"
    write_pdf(pdf_path, page_types=("text",), encrypted=True)
    document = make_pdf_document(private_root, pdf_path)

    with pytest.raises(EncryptedPdfError, match="password"):
        make_extractor(private_root).extract(document)


def test_rejects_unreadable_pdf(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    pdf_path = private_root / "uploads" / "2018" / "broken.pdf"
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    pdf_path.write_bytes(b"not a real PDF")
    document = make_pdf_document(private_root, pdf_path)

    with pytest.raises(UnreadablePdfError, match="unable to open"):
        make_extractor(private_root).extract(document)
