"""Tests for deterministic PDF visual-review queue generation and storage."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from cumcm_agent.cards.enums import EvidenceLevel
from cumcm_agent.ingestion.enums import DocumentSourceType
from cumcm_agent.ingestion.extraction_schemas import (
    PdfExtractionMetrics,
    PdfExtractionPolicy,
    PdfExtractionResult,
    PdfPageExtraction,
    PdfPageStatus,
)
from cumcm_agent.ingestion.extraction_store import JsonPdfExtractionStore
from cumcm_agent.ingestion.registry import JsonDocumentRegistry
from cumcm_agent.ingestion.schemas import SourceDocument
from cumcm_agent.ingestion.visual_review_exceptions import (
    VisualReviewQueueCorruptedError,
)
from cumcm_agent.ingestion.visual_review_queue import VisualReviewQueueGenerator
from cumcm_agent.ingestion.visual_review_schemas import (
    VisualReviewIssueType,
    VisualReviewQueueItem,
    VisualReviewResolution,
    VisualReviewStatus,
)
from cumcm_agent.ingestion.visual_review_store import JsonVisualReviewQueueStore

HASH_A = "a" * 64
HASH_B = "b" * 64
NOW = datetime(2026, 8, 2, tzinfo=UTC)


def register_document(private_root: Path, document_id: str = "document_2024_b159") -> None:
    """Persist one valid uploaded-PDF registry record."""

    JsonDocumentRegistry(private_root).save(
        SourceDocument(
            document_id=document_id,
            source_type=DocumentSourceType.UPLOADED_PDF,
            publication_year=2024,
            contest_name="CUMCM",
            problem_code="B",
            paper_code="B159",
            original_filename="(B159)paper.pdf",
            private_path="uploads/2024/B/(B159)paper.pdf",
            file_sha256=HASH_A,
            file_size_bytes=100,
            media_type="application/pdf",
        ),
        reject_duplicates=False,
    )


def save_extraction(
    private_root: Path,
    pages: list[PdfPageExtraction],
    *,
    document_id: str = "document_2024_b159",
    overwrite: bool = False,
) -> None:
    """Persist a page-aware extraction matching the registered source."""

    counts = {status: sum(page.status is status for page in pages) for status in PdfPageStatus}
    readable = counts[PdfPageStatus.TEXT] + counts[PdfPageStatus.SPARSE_TEXT]
    result = PdfExtractionResult(
        document_id=document_id,
        source_file_sha256=HASH_A,
        parser_version="6.14.2",
        evidence_level=EvidenceLevel.FULLTEXT,
        policy=PdfExtractionPolicy(),
        metrics=PdfExtractionMetrics(
            page_count=len(pages),
            text_page_count=counts[PdfPageStatus.TEXT],
            sparse_text_page_count=counts[PdfPageStatus.SPARSE_TEXT],
            image_only_page_count=counts[PdfPageStatus.IMAGE_ONLY],
            empty_page_count=counts[PdfPageStatus.EMPTY],
            error_page_count=counts[PdfPageStatus.ERROR],
            total_characters=sum(page.character_count for page in pages),
            readable_page_ratio=readable / len(pages),
        ),
        pages=pages,
    )
    JsonPdfExtractionStore(private_root).save(result, overwrite=overwrite)


def text_page(number: int = 1, text: str = "normal text") -> PdfPageExtraction:
    """Build one normal text page."""

    return PdfPageExtraction(
        page_number=number,
        status=PdfPageStatus.TEXT,
        text=text,
        character_count=len(text),
    )


def test_generator_detects_supported_issue_types(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    register_document(private_root)
    pages = [
        PdfPageExtraction(
            page_number=1,
            status=PdfPageStatus.SPARSE_TEXT,
            text="short",
            character_count=5,
        ),
        PdfPageExtraction(
            page_number=2,
            status=PdfPageStatus.IMAGE_ONLY,
            character_count=0,
            image_count=2,
        ),
        PdfPageExtraction(
            page_number=3,
            status=PdfPageStatus.EMPTY,
            character_count=0,
        ),
        PdfPageExtraction(
            page_number=4,
            status=PdfPageStatus.ERROR,
            character_count=0,
            warnings=["parser failed"],
        ),
        PdfPageExtraction(
            page_number=5,
            status=PdfPageStatus.TEXT,
            text="formula �",
            character_count=len("formula �"),
            warnings=["replaced 1 invalid Unicode surrogate code point(s)"],
        ),
    ]
    save_extraction(private_root, pages)

    summary, jsonl_path, csv_path = VisualReviewQueueGenerator(private_root).generate()
    items = JsonVisualReviewQueueStore(private_root).load()

    assert summary.active_candidate_count == 5
    assert summary.added_count == 5
    assert jsonl_path.is_file()
    assert csv_path.is_file()
    assert items[2].status is VisualReviewStatus.SKIPPED
    assert items[2].resolution is not None
    assert items[4].issue_types == [VisualReviewIssueType.INVALID_UNICODE]
    assert items[4].replacement_character_count == 1


def test_normal_text_pages_do_not_enter_queue(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    register_document(private_root)
    save_extraction(private_root, [text_page()])

    summary, _, _ = VisualReviewQueueGenerator(private_root).generate()

    assert summary.active_candidate_count == 0
    assert JsonVisualReviewQueueStore(private_root).load() == ()


def test_repeated_generation_preserves_existing_status_and_bytes(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    register_document(private_root)
    save_extraction(
        private_root,
        [
            PdfPageExtraction(
                page_number=1,
                status=PdfPageStatus.SPARSE_TEXT,
                text="short",
                character_count=5,
            )
        ],
    )
    generator = VisualReviewQueueGenerator(private_root)
    generator.generate()
    store = JsonVisualReviewQueueStore(private_root)
    item = store.load()[0].model_copy(
        update={
            "status": VisualReviewStatus.NEEDS_REVIEW,
            "updated_at": store.load()[0].created_at,
        }
    )
    store.save([item])
    before = store.jsonl_path.read_bytes()

    summary, _, _ = generator.generate()

    assert summary.reused_count == 1
    assert store.load()[0].status is VisualReviewStatus.NEEDS_REVIEW
    assert store.jsonl_path.read_bytes() == before


def test_changed_extraction_refreshes_item_to_pending(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    register_document(private_root)
    save_extraction(
        private_root,
        [
            PdfPageExtraction(
                page_number=1,
                status=PdfPageStatus.SPARSE_TEXT,
                text="short",
                character_count=5,
            )
        ],
    )
    generator = VisualReviewQueueGenerator(private_root)
    generator.generate()
    store = JsonVisualReviewQueueStore(private_root)
    completed = store.load()[0].model_copy(
        update={
            "status": VisualReviewStatus.COMPLETED,
            "updated_at": store.load()[0].created_at,
        }
    )
    store.save([completed])
    save_extraction(
        private_root,
        [
            PdfPageExtraction(
                page_number=1,
                status=PdfPageStatus.SPARSE_TEXT,
                text="different short text",
                character_count=len("different short text"),
            )
        ],
        overwrite=True,
    )

    summary, _, _ = generator.generate()
    refreshed = store.load()[0]

    assert summary.refreshed_count == 1
    assert refreshed.status is VisualReviewStatus.PENDING
    assert refreshed.resolution is None


def test_disappeared_issue_is_marked_resolved(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    register_document(private_root)
    save_extraction(
        private_root,
        [
            PdfPageExtraction(
                page_number=1,
                status=PdfPageStatus.SPARSE_TEXT,
                text="short",
                character_count=5,
            )
        ],
    )
    generator = VisualReviewQueueGenerator(private_root)
    generator.generate()
    save_extraction(private_root, [text_page()], overwrite=True)

    summary, _, _ = generator.generate()
    item = JsonVisualReviewQueueStore(private_root).load()[0]

    assert summary.resolved_count == 1
    assert item.status is VisualReviewStatus.RESOLVED
    assert item.resolution is not None
    assert item.resolution.reason == "issue_no_longer_detected"


def test_selective_generation_leaves_other_documents_unchanged(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    first = "document_2024_b159"
    second = "document_2024_c038"
    register_document(private_root, first)
    register_document(private_root, second)
    sparse = PdfPageExtraction(
        page_number=1,
        status=PdfPageStatus.SPARSE_TEXT,
        text="short",
        character_count=5,
    )
    save_extraction(private_root, [sparse], document_id=first)
    save_extraction(private_root, [sparse], document_id=second)
    generator = VisualReviewQueueGenerator(private_root)
    generator.generate()
    second_before = JsonVisualReviewQueueStore(private_root).load()[1]
    save_extraction(private_root, [text_page()], document_id=first, overwrite=True)

    generator.generate(document_ids=(first,))
    second_after = JsonVisualReviewQueueStore(private_root).load()[1]

    assert second_after == second_before


def test_empty_pages_can_be_excluded(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    register_document(private_root)
    save_extraction(
        private_root,
        [PdfPageExtraction(page_number=1, status=PdfPageStatus.EMPTY, character_count=0)],
    )

    summary, _, _ = VisualReviewQueueGenerator(private_root).generate(include_empty_pages=False)

    assert summary.active_candidate_count == 0


def test_store_rejects_duplicate_ids_and_corrupted_jsonl(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    store = JsonVisualReviewQueueStore(private_root)
    item = VisualReviewQueueItem(
        queue_item_id="visual_document_2024_b159_page_0001",
        document_id="document_2024_b159",
        page_number=1,
        publication_year=2024,
        problem_code="B",
        paper_code="B159",
        source_private_path="uploads/2024/B/paper.pdf",
        source_file_sha256=HASH_A,
        extraction_artifact_path="extracted_text/pdf/document_2024_b159.json",
        extraction_artifact_sha256=HASH_B,
        page_status=PdfPageStatus.EMPTY,
        issue_types=[VisualReviewIssueType.EMPTY_PAGE],
        page_character_count=0,
        image_count=0,
        replacement_character_count=0,
        status=VisualReviewStatus.SKIPPED,
        resolution=VisualReviewResolution(reason="blank", resolved_at=NOW),
        created_at=NOW,
        updated_at=NOW,
    )
    with pytest.raises(ValueError, match="unique"):
        store.save([item, item])

    store.queue_root.mkdir(parents=True, exist_ok=True)
    store.jsonl_path.write_text("{broken\n", encoding="utf-8")
    store.jsonl_path.write_text("{broken\n", encoding="utf-8")
    with pytest.raises(VisualReviewQueueCorruptedError, match="line 1"):
        store.load()


def test_store_rejects_root_outside_private_directory(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="under private_root"):
        JsonVisualReviewQueueStore(
            tmp_path / "private",
            queue_root=tmp_path / "public",
        )


def test_schema_rejects_unsorted_or_inconsistent_issues() -> None:
    common = dict(
        queue_item_id="visual_document_2024_b159_page_0001",
        document_id="document_2024_b159",
        page_number=1,
        publication_year=2024,
        source_private_path="uploads/2024/B/paper.pdf",
        source_file_sha256=HASH_A,
        extraction_artifact_path="extracted_text/pdf/document_2024_b159.json",
        extraction_artifact_sha256=HASH_B,
        page_status=PdfPageStatus.SPARSE_TEXT,
        page_character_count=1,
        image_count=0,
        replacement_character_count=1,
        created_at=NOW,
        updated_at=NOW,
    )
    with pytest.raises(ValueError, match="sorted and unique"):
        VisualReviewQueueItem(
            **common,
            issue_types=[
                VisualReviewIssueType.SPARSE_TEXT,
                VisualReviewIssueType.INVALID_UNICODE,
            ],
        )

    with pytest.raises(ValueError, match="invalid_unicode"):
        VisualReviewQueueItem(
            **common,
            issue_types=[VisualReviewIssueType.SPARSE_TEXT],
        )
