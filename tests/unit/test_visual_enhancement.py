"""Tests for selected, cost-bounded multimodal page enhancement."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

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
from cumcm_agent.ingestion.hashing import sha256_file
from cumcm_agent.ingestion.visual_enhancement_schemas import (
    RenderedPdfPage,
    VisualConfidence,
    VisualPageContent,
)
from cumcm_agent.ingestion.visual_enhancement_service import (
    NON_CHINESE_SUMMARY_WARNING,
    NON_CHINESE_TRANSCRIPTION_WARNING,
    NON_CHINESE_WARNINGS_WARNING,
    PROMPT_VERSION,
    VisualEnhancementService,
    enforce_chinese_review_language,
    select_visual_review_items,
)
from cumcm_agent.ingestion.visual_enhancement_store import JsonVisualEnhancementStore
from cumcm_agent.ingestion.visual_review_schemas import (
    VisualReviewIssueType,
    VisualReviewQueueItem,
    VisualReviewStatus,
)
from cumcm_agent.ingestion.visual_review_store import JsonVisualReviewQueueStore
from cumcm_agent.llm.fake import FakeProvider
from cumcm_agent.llm.schemas import ModelCapabilities

SOURCE_HASH = "a" * 64


class FakeRenderer:
    def __init__(self, private_root: Path) -> None:
        self.private_root = private_root
        self.calls = 0

    def render(
        self,
        *,
        document_id: str,
        page_number: int,
        source_private_path: str,
        expected_source_sha256: str,
        dpi: int = 144,
        overwrite: bool = False,
    ) -> RenderedPdfPage:
        self.calls += 1
        target = (
            self.private_root
            / "rendered_pages"
            / "pdf"
            / document_id
            / f"page_{page_number:04d}.png"
        )
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"synthetic-png")
        return RenderedPdfPage(
            document_id=document_id,
            page_number=page_number,
            source_private_path=source_private_path,
            source_file_sha256=expected_source_sha256,
            image_private_path=target.relative_to(self.private_root).as_posix(),
            image_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
            width_pixels=1200,
            height_pixels=1600,
            dpi=dpi,
        )


def output(*, warning: bool = False, low: bool = False) -> str:
    return json.dumps(
        {
            "page_kind": "formula",
            "transcription_markdown": "可见公式。",
            "latex_blocks": ["x^2+y^2=1"],
            "table_markdown": [],
            "code_blocks": [],
            "visual_summary": "一个公式页面。",
            "warnings": ["一个字形不确定。"] if warning else [],
            "confidence": "low" if low else "high",
            "review_required": warning or low,
        }
    )


def capabilities() -> ModelCapabilities:
    return ModelCapabilities(
        text_input=True,
        image_input=True,
        json_object_output=True,
        json_schema_output=True,
    )


def write_extraction(
    private_root: Path, *, document_id: str = "document_2024_b159"
) -> tuple[str, str]:
    path = private_root / "extracted_text" / "pdf" / f"{document_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "Formula text contains � and surrounding explanation."
    result = PdfExtractionResult(
        document_id=document_id,
        source_file_sha256=SOURCE_HASH,
        parser_version="6.14.2",
        evidence_level=EvidenceLevel.PARTIAL_TEXT,
        policy=PdfExtractionPolicy(),
        metrics=PdfExtractionMetrics(
            page_count=1,
            text_page_count=0,
            sparse_text_page_count=1,
            image_only_page_count=0,
            empty_page_count=0,
            error_page_count=0,
            total_characters=len(text),
            readable_page_ratio=1.0,
        ),
        pages=[
            PdfPageExtraction(
                page_number=1,
                status=PdfPageStatus.SPARSE_TEXT,
                text=text,
                character_count=len(text),
                image_count=1,
                warnings=["invalid Unicode surrogate replacements: 1"],
            )
        ],
    )
    path.write_text(result.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return path.relative_to(private_root).as_posix(), sha256_file(path)


def queue_item(private_root: Path, *, replacement_count: int = 1) -> VisualReviewQueueItem:
    extraction_path, extraction_hash = write_extraction(private_root)
    issues = [VisualReviewIssueType.SPARSE_TEXT]
    if replacement_count:
        issues.append(VisualReviewIssueType.INVALID_UNICODE)
    issues = sorted(issues, key=lambda issue: issue.value)
    return VisualReviewQueueItem(
        queue_item_id="visual_document_2024_b159_page_0001",
        document_id="document_2024_b159",
        page_number=1,
        publication_year=2024,
        problem_code="B",
        paper_code="B159",
        source_private_path="uploads/2024/B/(B159)test.pdf",
        source_file_sha256=SOURCE_HASH,
        extraction_artifact_path=extraction_path,
        extraction_artifact_sha256=extraction_hash,
        page_status=PdfPageStatus.SPARSE_TEXT,
        issue_types=issues,
        page_character_count=48,
        image_count=1,
        replacement_character_count=replacement_count,
        page_warnings=["invalid Unicode surrogate replacements: 1"] if replacement_count else [],
    )


def service(
    private_root: Path, result: str
) -> tuple[VisualEnhancementService, FakeProvider, FakeRenderer]:
    provider = FakeProvider([result], model="gpt-5.6-luna", capabilities=capabilities())
    renderer = FakeRenderer(private_root)
    return (
        VisualEnhancementService(private_root, provider=provider, renderer=renderer),
        provider,
        renderer,
    )


def test_selection_prioritizes_largest_invalid_unicode_candidate(tmp_path: Path) -> None:
    first = queue_item(tmp_path, replacement_count=1)
    second = first.model_copy(
        update={
            "queue_item_id": "visual_document_2024_b159_page_0002",
            "page_number": 2,
            "replacement_character_count": 20,
        }
    )
    selected = select_visual_review_items([first, second], max_pages=1)
    assert selected[0].page_number == 2


def test_selection_rejects_unbounded_page_count(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="between 1 and 25"):
        select_visual_review_items([queue_item(tmp_path)], max_pages=26)


def test_selection_requires_explicit_correction_retry(tmp_path: Path) -> None:
    item = queue_item(tmp_path).model_copy(
        update={"status": VisualReviewStatus.CORRECTION_REQUESTED}
    )

    assert select_visual_review_items([item], max_pages=1) == ()
    assert select_visual_review_items(
        [item],
        max_pages=1,
        retry_correction_requested=True,
    ) == (item,)


def test_prompt_v2_requires_source_language_and_chinese_review_text(tmp_path: Path) -> None:
    item = queue_item(tmp_path)
    prompt = VisualEnhancementService._prompt(item, "中文正文")

    assert PROMPT_VERSION == "visual-page-v2"
    assert "忠实保留页面原始语言" in prompt
    assert "不得用页面概述代替可见正文" in prompt
    assert "visual_summary 和 warnings 必须使用简体中文" in prompt
    assert "不要擅自修正" in prompt


def test_non_chinese_review_text_is_forced_back_to_human_review() -> None:
    result = VisualPageContent(
        page_kind="formula",
        transcription_markdown="A page of constraints.",
        latex_blocks=["x=1"],
        table_markdown=[],
        code_blocks=[],
        visual_summary="A formula page.",
        warnings=["One subscript is uncertain."],
        confidence=VisualConfidence.HIGH,
        review_required=True,
    )

    checked = enforce_chinese_review_language(result, source_text="这里有中文正文")

    assert checked.review_required is True
    assert NON_CHINESE_TRANSCRIPTION_WARNING in checked.warnings
    assert NON_CHINESE_SUMMARY_WARNING in checked.warnings
    assert NON_CHINESE_WARNINGS_WARNING in checked.warnings


def test_service_retries_correction_requested_only_when_explicit(tmp_path: Path) -> None:
    queue_store = JsonVisualReviewQueueStore(tmp_path)
    item = queue_item(tmp_path).model_copy(
        update={"status": VisualReviewStatus.CORRECTION_REQUESTED}
    )
    queue_store.save([item])
    visual_service, provider, _ = service(tmp_path, output())

    skipped = visual_service.run(model="gpt-5.6-luna", max_pages=1)
    assert skipped.selected_count == 0
    assert len(provider.requests) == 0

    completed = visual_service.run(
        model="gpt-5.6-luna",
        max_pages=1,
        retry_correction_requested=True,
    )
    assert completed.processed_count == 1
    assert queue_store.load()[0].status is VisualReviewStatus.COMPLETED


def test_service_writes_artifact_and_completes_queue(tmp_path: Path) -> None:
    queue_store = JsonVisualReviewQueueStore(tmp_path)
    queue_store.save([queue_item(tmp_path)])
    visual_service, provider, renderer = service(tmp_path, output())
    summary = visual_service.run(model="gpt-5.6-luna", max_pages=1)
    assert summary.processed_count == 1
    assert summary.completed_count == 1
    assert summary.failed_count == 0
    assert renderer.calls == 1
    assert provider.requests[0].images[0].image_sha256 is not None
    assert provider.requests[0].response_format.value == "json_schema"
    assert queue_store.load()[0].status is VisualReviewStatus.COMPLETED
    artifact = JsonVisualEnhancementStore(tmp_path).get("document_2024_b159", 1)
    assert artifact.result.latex_blocks == ["x^2+y^2=1"]
    assert artifact.prompt_version == PROMPT_VERSION
    assert artifact.prompt_version == "visual-page-v2"


def test_uncertain_result_enters_needs_review(tmp_path: Path) -> None:
    queue_store = JsonVisualReviewQueueStore(tmp_path)
    queue_store.save([queue_item(tmp_path)])
    visual_service, _, _ = service(tmp_path, output(warning=True))
    summary = visual_service.run(model="gpt-5.6-luna", max_pages=1)
    assert summary.needs_review_count == 1
    assert queue_store.load()[0].status is VisualReviewStatus.NEEDS_REVIEW


def test_existing_matching_artifact_is_reused(tmp_path: Path) -> None:
    queue_store = JsonVisualReviewQueueStore(tmp_path)
    item = queue_item(tmp_path)
    queue_store.save([item])
    visual_service, _, renderer = service(tmp_path, output())
    visual_service.run(model="gpt-5.6-luna", max_pages=1)
    completed = queue_store.load()[0]
    queue_store.save([completed.model_copy(update={"status": VisualReviewStatus.PENDING})])
    second_provider = FakeProvider([], model="gpt-5.6-luna", capabilities=capabilities())
    second = VisualEnhancementService(
        tmp_path,
        provider=second_provider,
        renderer=renderer,
        queue_store=queue_store,
    )
    summary = second.run(model="gpt-5.6-luna", max_pages=1)
    assert summary.reused_count == 1
    assert summary.processed_count == 0
    assert len(second_provider.requests) == 0
    assert renderer.calls == 1


def test_changed_extraction_is_failed_without_provider_call(tmp_path: Path) -> None:
    queue_store = JsonVisualReviewQueueStore(tmp_path)
    item = queue_item(tmp_path)
    queue_store.save([item])
    extraction_path = tmp_path / item.extraction_artifact_path
    extraction_path.write_text(
        extraction_path.read_text(encoding="utf-8") + "changed", encoding="utf-8"
    )
    visual_service, provider, renderer = service(tmp_path, output())
    summary = visual_service.run(model="gpt-5.6-luna", max_pages=1)
    assert summary.failed_count == 1
    assert "VisualEnhancementSourceChangedError" in summary.failure_messages[0]
    assert len(provider.requests) == 0
    assert renderer.calls == 0
    assert queue_store.load()[0].status is VisualReviewStatus.FAILED


def test_low_confidence_without_review_flag_is_invalid() -> None:
    with pytest.raises(ValidationError, match="must require review"):
        VisualPageContent(
            page_kind="formula",
            transcription_markdown="",
            latex_blocks=[],
            table_markdown=[],
            code_blocks=[],
            visual_summary="uncertain",
            warnings=[],
            confidence=VisualConfidence.LOW,
            review_required=False,
        )


def test_document_filter_keeps_other_candidates_unselected(tmp_path: Path) -> None:
    first = queue_item(tmp_path)
    second = first.model_copy(
        update={
            "queue_item_id": "visual_document_2024_c038_page_0001",
            "document_id": "document_2024_c038",
            "source_private_path": "uploads/2024/C/(C038)test.pdf",
        }
    )
    selected = select_visual_review_items(
        [first, second], document_ids={"document_2024_c038"}, max_pages=5
    )
    assert [item.document_id for item in selected] == ["document_2024_c038"]
