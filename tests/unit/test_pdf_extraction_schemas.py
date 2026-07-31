"""Tests for PDF extraction artifact schemas."""

from __future__ import annotations

from datetime import datetime

import pytest
from pydantic import ValidationError

from cumcm_agent.cards.enums import EvidenceLevel
from cumcm_agent.ingestion.extraction_schemas import (
    PdfExtractionMetrics,
    PdfExtractionPolicy,
    PdfExtractionResult,
    PdfPageExtraction,
    PdfPageStatus,
)


def make_result() -> PdfExtractionResult:
    page = PdfPageExtraction(
        page_number=1,
        status=PdfPageStatus.TEXT,
        text="modeling text",
        character_count=13,
    )
    metrics = PdfExtractionMetrics(
        page_count=1,
        text_page_count=1,
        sparse_text_page_count=0,
        image_only_page_count=0,
        empty_page_count=0,
        error_page_count=0,
        total_characters=13,
        readable_page_ratio=1.0,
    )
    return PdfExtractionResult(
        document_id="document_2018_b217",
        source_file_sha256="A" * 64,
        parser_version="5.9.0",
        evidence_level=EvidenceLevel.FULLTEXT,
        policy=PdfExtractionPolicy(
            min_text_characters_per_page=10,
            fulltext_min_page_coverage=0.8,
            fulltext_min_total_characters=10,
        ),
        metrics=metrics,
        pages=[page],
    )


def test_result_json_round_trip() -> None:
    result = make_result()

    restored = PdfExtractionResult.model_validate_json(result.model_dump_json())

    assert restored == result
    assert isinstance(restored.extracted_at, datetime)
    assert restored.source_file_sha256 == "a" * 64


def test_page_rejects_inconsistent_character_count() -> None:
    with pytest.raises(ValidationError, match="character_count"):
        PdfPageExtraction(
            page_number=1,
            status=PdfPageStatus.TEXT,
            text="abc",
            character_count=2,
        )


def test_page_rejects_image_status_without_image() -> None:
    with pytest.raises(ValidationError, match="image_count"):
        PdfPageExtraction(
            page_number=1,
            status=PdfPageStatus.IMAGE_ONLY,
            text="",
            character_count=0,
        )


def test_metrics_reject_mismatched_page_total() -> None:
    with pytest.raises(ValidationError, match="sum to page_count"):
        PdfExtractionMetrics(
            page_count=2,
            text_page_count=1,
            sparse_text_page_count=0,
            image_only_page_count=0,
            empty_page_count=0,
            error_page_count=0,
            total_characters=10,
            readable_page_ratio=0.5,
        )


def test_result_rejects_non_sequential_pages() -> None:
    values = make_result().model_dump()
    values["pages"][0]["page_number"] = 2

    with pytest.raises(ValidationError, match="numbered from one"):
        PdfExtractionResult.model_validate(values)
