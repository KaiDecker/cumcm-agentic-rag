"""Page-aware PDF text extraction with provenance and quality diagnostics."""

from __future__ import annotations

from importlib.metadata import version
from pathlib import Path

from pypdf import PageObject, PdfReader
from pypdf.errors import PdfReadError

from cumcm_agent.cards.enums import EvidenceLevel
from cumcm_agent.ingestion.enums import DocumentSourceType
from cumcm_agent.ingestion.extraction_exceptions import (
    EncryptedPdfError,
    SourceFileChangedError,
    UnreadablePdfError,
    UnsupportedSourceDocumentError,
)
from cumcm_agent.ingestion.extraction_schemas import (
    PdfExtractionMetrics,
    PdfExtractionPolicy,
    PdfExtractionResult,
    PdfPageExtraction,
    PdfPageStatus,
)
from cumcm_agent.ingestion.hashing import sha256_file
from cumcm_agent.ingestion.schemas import SourceDocument, normalize_private_path


class PdfTextExtractor:
    """Extract page text from registered PDFs without OCR or LLM calls."""

    def __init__(
        self,
        private_root: Path,
        *,
        policy: PdfExtractionPolicy | None = None,
    ) -> None:
        self.private_root = private_root.resolve()
        self.policy = policy or PdfExtractionPolicy()

    def extract(self, document: SourceDocument) -> PdfExtractionResult:
        """Validate source identity and extract page-aware text."""

        if document.source_type is not DocumentSourceType.UPLOADED_PDF:
            raise UnsupportedSourceDocumentError(
                "PDF extraction requires an uploaded_pdf source document"
            )

        if document.private_path is None or document.file_sha256 is None:
            raise UnsupportedSourceDocumentError(
                "registered PDF is missing private_path or file_sha256"
            )

        source_path = self._resolve_source_path(document.private_path)
        actual_sha256 = sha256_file(source_path)
        if actual_sha256 != document.file_sha256:
            raise SourceFileChangedError(
                f"registered hash does not match source file: {document.document_id}"
            )

        warnings: list[str] = []
        try:
            reader = PdfReader(source_path, strict=False)
        except (OSError, PdfReadError, ValueError) as exc:
            raise UnreadablePdfError(f"unable to open PDF: {source_path}") from exc

        if reader.is_encrypted:
            try:
                decrypt_result = reader.decrypt("")
            except Exception as exc:
                raise EncryptedPdfError(
                    f"encrypted PDF requires a password: {document.document_id}"
                ) from exc
            if decrypt_result == 0:
                raise EncryptedPdfError(
                    f"encrypted PDF requires a password: {document.document_id}"
                )
            warnings.append("encrypted PDF opened with an empty password")

        if len(reader.pages) == 0:
            raise UnreadablePdfError(f"PDF contains no pages: {source_path}")

        pages = [
            self._extract_page(page, page_number=index)
            for index, page in enumerate(reader.pages, start=1)
        ]
        invalid_unicode_page_count = sum(
            any("invalid Unicode surrogate" in warning for warning in page.warnings)
            for page in pages
        )
        if invalid_unicode_page_count:
            warnings.append(
                f"{invalid_unicode_page_count} page(s) contained invalid Unicode surrogate "
                "code points; replacement markers were inserted"
            )

        metrics = self._build_metrics(pages)
        evidence_level = self._classify_evidence(metrics)

        if metrics.image_only_page_count:
            warnings.append(
                f"{metrics.image_only_page_count} page(s) appear image-only; OCR was not run"
            )
        if metrics.error_page_count:
            warnings.append(f"{metrics.error_page_count} page(s) failed text extraction")
        if evidence_level is EvidenceLevel.PARTIAL_TEXT:
            warnings.append("PDF text extraction is incomplete or sparse")
        if evidence_level is EvidenceLevel.METADATA_ONLY:
            warnings.append("PDF produced no extractable text or detectable page images")

        return PdfExtractionResult(
            document_id=document.document_id,
            source_file_sha256=actual_sha256,
            parser_version=version("pypdf"),
            evidence_level=evidence_level,
            policy=self.policy,
            metrics=metrics,
            pages=pages,
            warnings=warnings,
        )

    def _resolve_source_path(self, private_path: str) -> Path:
        """Resolve a normalized private path while enforcing uploads containment."""

        normalized = normalize_private_path(private_path)
        candidate = (self.private_root / Path(normalized)).resolve()

        if not candidate.is_relative_to(self.private_root):
            raise UnsupportedSourceDocumentError("registered PDF path escapes the private root")
        if not candidate.is_file():
            raise UnsupportedSourceDocumentError(
                f"registered PDF file does not exist: {normalized}"
            )

        return candidate

    def _extract_page(self, page: PageObject, *, page_number: int) -> PdfPageExtraction:
        """Extract one page while isolating page-specific parser failures."""

        warnings: list[str] = []
        image_count = self._count_images(page, warnings)

        try:
            extract_text = page.extract_text
            raw_text = extract_text() or ""
        except Exception as exc:
            return PdfPageExtraction(
                page_number=page_number,
                status=PdfPageStatus.ERROR,
                text="",
                character_count=0,
                image_count=image_count,
                warnings=[*warnings, f"text extraction failed: {type(exc).__name__}"],
            )

        text, invalid_unicode_count = self._normalize_extracted_text(raw_text)
        if invalid_unicode_count:
            warnings.append(
                f"replaced {invalid_unicode_count} invalid Unicode surrogate code point(s)"
            )
        character_count = len(text)

        if character_count >= self.policy.min_text_characters_per_page:
            status = PdfPageStatus.TEXT
        elif character_count > 0:
            status = PdfPageStatus.SPARSE_TEXT
        elif image_count > 0:
            status = PdfPageStatus.IMAGE_ONLY
        else:
            status = PdfPageStatus.EMPTY

        return PdfPageExtraction(
            page_number=page_number,
            status=status,
            text=text,
            character_count=character_count,
            image_count=image_count,
            warnings=warnings,
        )

    @staticmethod
    def _count_images(page: PageObject, warnings: list[str]) -> int:
        """Return a best-effort image count without decoding image bytes."""

        try:
            images = page.images
            return len(images)
        except Exception as exc:
            warnings.append(f"image inspection failed: {type(exc).__name__}")
            return 0

    @staticmethod
    def _normalize_extracted_text(text: str) -> tuple[str, int]:
        """Normalize parser output and replace invalid Unicode surrogate code points."""

        invalid_unicode_count = 0
        sanitized_characters: list[str] = []
        for character in text:
            if 0xD800 <= ord(character) <= 0xDFFF:
                sanitized_characters.append("\ufffd")
                invalid_unicode_count += 1
            else:
                sanitized_characters.append(character)

        sanitized = "".join(sanitized_characters)
        normalized = sanitized.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
        lines = [line.rstrip() for line in normalized.split("\n")]
        return "\n".join(lines).strip(), invalid_unicode_count

    @staticmethod
    def _build_metrics(pages: list[PdfPageExtraction]) -> PdfExtractionMetrics:
        """Aggregate page status and text-volume metrics."""

        page_count = len(pages)
        text_page_count = sum(page.status is PdfPageStatus.TEXT for page in pages)
        sparse_text_page_count = sum(page.status is PdfPageStatus.SPARSE_TEXT for page in pages)
        image_only_page_count = sum(page.status is PdfPageStatus.IMAGE_ONLY for page in pages)
        empty_page_count = sum(page.status is PdfPageStatus.EMPTY for page in pages)
        error_page_count = sum(page.status is PdfPageStatus.ERROR for page in pages)
        readable_pages = text_page_count + sparse_text_page_count

        return PdfExtractionMetrics(
            page_count=page_count,
            text_page_count=text_page_count,
            sparse_text_page_count=sparse_text_page_count,
            image_only_page_count=image_only_page_count,
            empty_page_count=empty_page_count,
            error_page_count=error_page_count,
            total_characters=sum(page.character_count for page in pages),
            readable_page_ratio=readable_pages / page_count,
        )

    def _classify_evidence(self, metrics: PdfExtractionMetrics) -> EvidenceLevel:
        """Classify available evidence from extraction coverage and text volume."""

        if metrics.total_characters == 0:
            if metrics.image_only_page_count > 0:
                return EvidenceLevel.IMAGE_ONLY
            return EvidenceLevel.METADATA_ONLY

        fulltext_eligible = (
            metrics.readable_page_ratio >= self.policy.fulltext_min_page_coverage
            and metrics.total_characters >= self.policy.fulltext_min_total_characters
            and metrics.error_page_count == 0
        )
        if fulltext_eligible:
            return EvidenceLevel.FULLTEXT

        return EvidenceLevel.PARTIAL_TEXT
