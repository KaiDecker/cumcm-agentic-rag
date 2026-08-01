"""Shared synthetic extraction factory for segmentation tests."""

from __future__ import annotations

from datetime import UTC, datetime

from cumcm_agent.cards.enums import EvidenceLevel
from cumcm_agent.ingestion.extraction_schemas import (
    PdfExtractionMetrics,
    PdfExtractionPolicy,
    PdfExtractionResult,
    PdfPageExtraction,
    PdfPageStatus,
)

NOW = datetime(2026, 8, 1, tzinfo=UTC)


def make_extraction(
    page_texts: list[str],
    *,
    statuses: list[PdfPageStatus] | None = None,
) -> PdfExtractionResult:
    """Build a valid extraction result from synthetic page text."""

    actual_statuses = statuses or [PdfPageStatus.TEXT] * len(page_texts)
    pages = [
        PdfPageExtraction(
            page_number=index,
            status=status,
            text=text if status in {PdfPageStatus.TEXT, PdfPageStatus.SPARSE_TEXT} else "",
            character_count=(
                len(text) if status in {PdfPageStatus.TEXT, PdfPageStatus.SPARSE_TEXT} else 0
            ),
            image_count=1 if status is PdfPageStatus.IMAGE_ONLY else 0,
        )
        for index, (text, status) in enumerate(
            zip(page_texts, actual_statuses, strict=True),
            start=1,
        )
    ]
    text_count = sum(page.status is PdfPageStatus.TEXT for page in pages)
    sparse_count = sum(page.status is PdfPageStatus.SPARSE_TEXT for page in pages)
    image_count = sum(page.status is PdfPageStatus.IMAGE_ONLY for page in pages)
    empty_count = sum(page.status is PdfPageStatus.EMPTY for page in pages)
    error_count = sum(page.status is PdfPageStatus.ERROR for page in pages)
    return PdfExtractionResult(
        document_id="document_2018_a001",
        source_file_sha256="a" * 64,
        parser_version="5.9.0",
        evidence_level=EvidenceLevel.FULLTEXT,
        policy=PdfExtractionPolicy(
            min_text_characters_per_page=1,
            fulltext_min_page_coverage=0.1,
            fulltext_min_total_characters=1,
        ),
        metrics=PdfExtractionMetrics(
            page_count=len(pages),
            text_page_count=text_count,
            sparse_text_page_count=sparse_count,
            image_only_page_count=image_count,
            empty_page_count=empty_count,
            error_page_count=error_count,
            total_characters=sum(page.character_count for page in pages),
            readable_page_ratio=(text_count + sparse_count) / len(pages),
        ),
        pages=pages,
        extracted_at=NOW,
    )
