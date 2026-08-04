"""Tests for promoting only current approved visual page artifacts."""

from __future__ import annotations

from datetime import UTC, datetime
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
from cumcm_agent.ingestion.visual_adjudication_schemas import (
    VisualAdjudicationAction,
    VisualAdjudicationEvent,
    build_visual_review_event_id,
)
from cumcm_agent.ingestion.visual_adjudication_store import (
    JsonVisualAdjudicationStore,
)
from cumcm_agent.ingestion.visual_enhancement_schemas import (
    RenderedPdfPage,
    VisualEnhancementArtifact,
    VisualPageContent,
)
from cumcm_agent.ingestion.visual_enhancement_store import (
    JsonVisualEnhancementStore,
)
from cumcm_agent.ingestion.visual_promotion_schemas import (
    ApprovedVisualPagePromotion,
)
from cumcm_agent.ingestion.visual_promotion_service import (
    ApprovedVisualPromotionService,
    build_promoted_markdown,
)
from cumcm_agent.ingestion.visual_promotion_store import JsonVisualPromotionStore
from cumcm_agent.ingestion.visual_review_schemas import (
    VisualReviewIssueType,
    VisualReviewQueueItem,
    VisualReviewStatus,
)
from cumcm_agent.ingestion.visual_review_store import JsonVisualReviewQueueStore
from cumcm_agent.llm.schemas import LlmImageDetail, LlmProviderName

SOURCE_HASH = "a" * 64
NOW = datetime(2026, 8, 4, tzinfo=UTC)


def visual_content(*, transcription: str = "已批准的视觉转录") -> VisualPageContent:
    return VisualPageContent(
        page_kind="formula",
        transcription_markdown=transcription,
        latex_blocks=[r"x^2+y^2=1"],
        table_markdown=[],
        code_blocks=[],
        visual_summary="公式页面。",
        warnings=[],
        confidence="high",
        review_required=False,
    )


def write_extraction(
    private_root: Path,
    *,
    document_id: str,
    page_text: str = "原始提取包含乱码 �。",
) -> tuple[str, str]:
    path = private_root / "extracted_text" / "pdf" / f"{document_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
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
            total_characters=len(page_text),
            readable_page_ratio=1.0,
        ),
        pages=[
            PdfPageExtraction(
                page_number=1,
                status=PdfPageStatus.SPARSE_TEXT,
                text=page_text,
                character_count=len(page_text),
                image_count=1,
                warnings=["invalid Unicode surrogate replacements: 1"],
            )
        ],
    )
    path.write_text(result.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return path.relative_to(private_root).as_posix(), sha256_file(path)


def build_item(
    private_root: Path,
    *,
    document_id: str = "document_demo_001",
    status: VisualReviewStatus = VisualReviewStatus.APPROVED,
) -> VisualReviewQueueItem:
    extraction_path, extraction_hash = write_extraction(
        private_root,
        document_id=document_id,
    )
    return VisualReviewQueueItem(
        queue_item_id=f"visual_{document_id}_page_0001",
        document_id=document_id,
        page_number=1,
        publication_year=2024,
        problem_code="B",
        paper_code="DEMO",
        source_private_path="uploads/2024/B/(DEMO)paper.pdf",
        source_file_sha256=SOURCE_HASH,
        extraction_artifact_path=extraction_path,
        extraction_artifact_sha256=extraction_hash,
        page_status=PdfPageStatus.SPARSE_TEXT,
        issue_types=[
            VisualReviewIssueType.INVALID_UNICODE,
            VisualReviewIssueType.SPARSE_TEXT,
        ],
        page_character_count=12,
        image_count=1,
        replacement_character_count=1,
        page_warnings=["invalid Unicode surrogate replacements: 1"],
        status=status,
    )


def save_visual(
    private_root: Path,
    item: VisualReviewQueueItem,
    *,
    content: VisualPageContent | None = None,
    model: str = "qwen-demo",
) -> tuple[VisualEnhancementArtifact, str]:
    image_path = private_root / "rendered_pages" / "pdf" / item.document_id / "page_0001.png"
    image_path.parent.mkdir(parents=True, exist_ok=True)
    image_path.write_bytes(b"demo-png-bytes")
    artifact = VisualEnhancementArtifact(
        queue_item_id=item.queue_item_id,
        document_id=item.document_id,
        page_number=item.page_number,
        source_private_path=item.source_private_path,
        source_file_sha256=item.source_file_sha256,
        extraction_artifact_path=item.extraction_artifact_path,
        extraction_artifact_sha256=item.extraction_artifact_sha256,
        rendered_page=RenderedPdfPage(
            document_id=item.document_id,
            page_number=item.page_number,
            source_private_path=item.source_private_path,
            source_file_sha256=item.source_file_sha256,
            image_private_path=image_path.relative_to(private_root).as_posix(),
            image_sha256=sha256_file(image_path),
            width_pixels=100,
            height_pixels=200,
            dpi=144,
        ),
        provider=LlmProviderName.QWEN,
        model=model,
        prompt_version="visual-page-v2",
        image_detail=LlmImageDetail.HIGH,
        request_id="request-demo",
        attempt_count=1,
        latency_ms=10,
        generated_at=NOW,
        result=content or visual_content(),
    )
    path = JsonVisualEnhancementStore(private_root).save(artifact, overwrite=True)
    return artifact, sha256_file(path)


def save_decision(
    private_root: Path,
    item: VisualReviewQueueItem,
    artifact_hash: str,
    action: VisualAdjudicationAction,
) -> VisualAdjudicationEvent:
    notes = [] if action is VisualAdjudicationAction.APPROVED else ["review changed"]
    event = VisualAdjudicationEvent(
        event_id=build_visual_review_event_id(
            queue_item_id=item.queue_item_id,
            artifact_sha256=artifact_hash,
            action=action,
            reviewer="demo-reviewer",
            notes=notes,
        ),
        queue_item_id=item.queue_item_id,
        document_id=item.document_id,
        page_number=item.page_number,
        action=action,
        reviewer="demo-reviewer",
        reviewed_at=NOW,
        notes=notes,
        artifact_private_path=(f"visual_enhancements/pdf/{item.document_id}/page_0001.json"),
        artifact_sha256=artifact_hash,
    )
    store = JsonVisualAdjudicationStore(private_root)
    events = list(store.load())
    events.append(event)
    store.save(events)
    return event


def prepare_approved(
    private_root: Path,
    *,
    document_id: str = "document_demo_001",
) -> VisualReviewQueueItem:
    item = build_item(private_root, document_id=document_id)
    JsonVisualReviewQueueStore(private_root).save([item])
    _, artifact_hash = save_visual(private_root, item)
    save_decision(
        private_root,
        item,
        artifact_hash,
        VisualAdjudicationAction.APPROVED,
    )
    return item


def test_build_promoted_markdown_prefers_transcription() -> None:
    result = visual_content(transcription="正文\n\n$$x=1$$")
    assert build_promoted_markdown(result) == "正文\n\n$$x=1$$"


def test_build_promoted_markdown_falls_back_to_formula_blocks() -> None:
    result = visual_content(transcription="")
    promoted = build_promoted_markdown(result)
    assert promoted.startswith("## 公式")
    assert "x^2+y^2=1" in promoted


def test_dry_run_selects_approved_page_without_writing(tmp_path: Path) -> None:
    item = prepare_approved(tmp_path)
    summary = ApprovedVisualPromotionService(tmp_path).run()
    assert summary.execute is False
    assert summary.selected_count == 1
    assert summary.eligible_count == 1
    assert summary.failed_count == 0
    assert summary.candidates[0].queue_item_id == item.queue_item_id
    assert not JsonVisualPromotionStore(tmp_path).exists(item.document_id, 1)


def test_execute_writes_promotion_without_changing_extraction(tmp_path: Path) -> None:
    item = prepare_approved(tmp_path)
    extraction_path = tmp_path / item.extraction_artifact_path
    before = extraction_path.read_bytes()
    summary = ApprovedVisualPromotionService(tmp_path).run(execute=True)
    assert summary.promoted_count == 1
    assert summary.replaced_count == 0
    assert summary.reused_count == 0
    assert extraction_path.read_bytes() == before
    promoted = JsonVisualPromotionStore(tmp_path).get(item.document_id, 1)
    assert promoted.original_text == "原始提取包含乱码 �。"
    assert promoted.promoted_markdown == "已批准的视觉转录"
    assert promoted.visual_artifact_sha256 == summary.candidates[0].visual_artifact_sha256


def test_repeated_execution_reuses_identical_promotion(tmp_path: Path) -> None:
    prepare_approved(tmp_path)
    service = ApprovedVisualPromotionService(tmp_path)
    first = service.run(execute=True)
    second = service.run(execute=True)
    assert first.promoted_count == 1
    assert second.promoted_count == 0
    assert second.reused_count == 1
    assert second.replaced_count == 0


def test_stale_approval_cannot_be_promoted(tmp_path: Path) -> None:
    item = prepare_approved(tmp_path)
    save_visual(
        tmp_path,
        item,
        content=visual_content(transcription="重新生成后的内容"),
        model="qwen-demo-v2",
    )
    summary = ApprovedVisualPromotionService(tmp_path).run(execute=True)
    assert summary.selected_count == 1
    assert summary.eligible_count == 0
    assert summary.failed_count == 1
    assert "effective approval" in summary.failure_messages[0]
    assert not JsonVisualPromotionStore(tmp_path).exists(item.document_id, 1)


def test_latest_rejection_overrides_approval_for_same_artifact(tmp_path: Path) -> None:
    item = prepare_approved(tmp_path)
    artifact_path = JsonVisualEnhancementStore(tmp_path).artifact_path(item.document_id, 1)
    save_decision(
        tmp_path,
        item,
        sha256_file(artifact_path),
        VisualAdjudicationAction.REJECTED,
    )
    summary = ApprovedVisualPromotionService(tmp_path).run(execute=True)
    assert summary.eligible_count == 0
    assert summary.failed_count == 1
    assert "effective approval" in summary.failure_messages[0]


def test_nonapproved_queue_item_is_not_selected(tmp_path: Path) -> None:
    item = build_item(tmp_path, status=VisualReviewStatus.NEEDS_REVIEW)
    JsonVisualReviewQueueStore(tmp_path).save([item])
    _, artifact_hash = save_visual(tmp_path, item)
    save_decision(
        tmp_path,
        item,
        artifact_hash,
        VisualAdjudicationAction.APPROVED,
    )
    summary = ApprovedVisualPromotionService(tmp_path).run(execute=True)
    assert summary.selected_count == 0
    assert summary.failed_count == 0


def test_filters_and_max_pages_are_deterministic(tmp_path: Path) -> None:
    first = prepare_approved(tmp_path, document_id="document_demo_001")
    second = build_item(tmp_path, document_id="document_demo_002")
    queue = list(JsonVisualReviewQueueStore(tmp_path).load())
    queue.append(second)
    JsonVisualReviewQueueStore(tmp_path).save(queue)
    _, second_hash = save_visual(tmp_path, second)
    save_decision(
        tmp_path,
        second,
        second_hash,
        VisualAdjudicationAction.APPROVED,
    )
    service = ApprovedVisualPromotionService(tmp_path)
    limited = service.run(max_pages=1)
    filtered = service.run(document_ids={second.document_id})
    assert limited.candidates[0].queue_item_id == first.queue_item_id
    assert [row.document_id for row in filtered.candidates] == [second.document_id]


def test_promotion_schema_rejects_tampered_identity(tmp_path: Path) -> None:
    item = prepare_approved(tmp_path)
    ApprovedVisualPromotionService(tmp_path).run(execute=True)
    artifact = JsonVisualPromotionStore(tmp_path).get(item.document_id, 1)
    payload = artifact.model_dump(mode="json")
    payload["promotion_id"] = "visual_promotion_" + "0" * 64
    with pytest.raises(ValidationError, match="canonical provenance"):
        ApprovedVisualPagePromotion.model_validate(payload)


def test_current_validation_fails_after_visual_regeneration(tmp_path: Path) -> None:
    item = prepare_approved(tmp_path)
    service = ApprovedVisualPromotionService(tmp_path)
    service.run(execute=True)
    promoted = JsonVisualPromotionStore(tmp_path).get(item.document_id, 1)
    assert service.is_current(promoted) is True
    save_visual(
        tmp_path,
        item,
        content=visual_content(transcription="新视觉版本"),
        model="qwen-demo-v2",
    )
    assert service.is_current(promoted) is False
