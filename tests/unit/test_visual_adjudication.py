"""Tests for append-only human adjudication of visual artifacts."""

from __future__ import annotations

import json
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
from cumcm_agent.ingestion.visual_adjudication_cli import main
from cumcm_agent.ingestion.visual_adjudication_exceptions import (
    VisualAdjudicationArtifactMismatchError,
    VisualAdjudicationLedgerCorruptedError,
)
from cumcm_agent.ingestion.visual_adjudication_schemas import (
    EffectiveVisualReviewState,
    VisualAdjudicationAction,
    VisualAdjudicationEvent,
    build_visual_review_event_id,
)
from cumcm_agent.ingestion.visual_adjudication_service import (
    VisualAdjudicationService,
)
from cumcm_agent.ingestion.visual_adjudication_store import (
    JsonVisualAdjudicationStore,
)
from cumcm_agent.ingestion.visual_enhancement_schemas import (
    RenderedPdfPage,
    VisualConfidence,
    VisualEnhancementArtifact,
    VisualPageContent,
)
from cumcm_agent.ingestion.visual_enhancement_service import (
    select_visual_review_items,
)
from cumcm_agent.ingestion.visual_enhancement_store import (
    JsonVisualEnhancementStore,
)
from cumcm_agent.ingestion.visual_review_schemas import (
    VisualReviewIssueType,
    VisualReviewQueueItem,
    VisualReviewStatus,
)
from cumcm_agent.ingestion.visual_review_store import JsonVisualReviewQueueStore
from cumcm_agent.llm.schemas import LlmImageDetail

SOURCE_HASH = "a" * 64
NOW = datetime(2026, 8, 3, tzinfo=UTC)
QUEUE_ID = "visual_document_demo_001_page_0001"
DOCUMENT_ID = "document_demo_001"


def _write_extraction(private_root: Path) -> tuple[str, str]:
    text = "Extracted text with one uncertain formula symbol."
    result = PdfExtractionResult(
        document_id=DOCUMENT_ID,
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
            )
        ],
    )
    path = private_root / "extracted_text" / "pdf" / f"{DOCUMENT_ID}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(result.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return path.relative_to(private_root).as_posix(), sha256_file(path)


def _queue_item(private_root: Path) -> VisualReviewQueueItem:
    extraction_path, extraction_hash = _write_extraction(private_root)
    return VisualReviewQueueItem(
        queue_item_id=QUEUE_ID,
        document_id=DOCUMENT_ID,
        page_number=1,
        publication_year=2024,
        problem_code="B",
        paper_code="B159",
        source_private_path="uploads/2024/B/(B159)test.pdf",
        source_file_sha256=SOURCE_HASH,
        extraction_artifact_path=extraction_path,
        extraction_artifact_sha256=extraction_hash,
        page_status=PdfPageStatus.SPARSE_TEXT,
        issue_types=[VisualReviewIssueType.SPARSE_TEXT],
        page_character_count=48,
        image_count=1,
        replacement_character_count=0,
        status=VisualReviewStatus.NEEDS_REVIEW,
        created_at=NOW,
        updated_at=NOW,
    )


def _artifact(
    item: VisualReviewQueueItem, *, summary: str = "A formula page."
) -> VisualEnhancementArtifact:
    return VisualEnhancementArtifact(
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
            image_private_path=(
                f"rendered_pages/pdf/{item.document_id}/page_{item.page_number:04d}.png"
            ),
            image_sha256="b" * 64,
            width_pixels=1200,
            height_pixels=1600,
            dpi=144,
        ),
        provider="qwen",
        model="qwen3.7-flash",
        prompt_version="visual-page-v1",
        image_detail=LlmImageDetail.HIGH,
        request_id="00000000-0000-0000-0000-000000000001",
        attempt_count=1,
        latency_ms=100,
        generated_at=NOW,
        result=VisualPageContent(
            page_kind="formula",
            transcription_markdown="Visible equation.",
            latex_blocks=["x^2+y^2=1"],
            table_markdown=[],
            code_blocks=[],
            visual_summary=summary,
            warnings=["One glyph is uncertain."],
            confidence=VisualConfidence.MEDIUM,
            review_required=True,
        ),
    )


def _prepare(private_root: Path) -> tuple[VisualReviewQueueItem, VisualAdjudicationService]:
    item = _queue_item(private_root)
    JsonVisualReviewQueueStore(private_root).save([item])
    artifact = _artifact(item)
    image_path = private_root / artifact.rendered_page.image_private_path
    image_path.parent.mkdir(parents=True, exist_ok=True)
    image_path.write_bytes(b"synthetic-rendered-page")
    artifact = artifact.model_copy(
        update={
            "rendered_page": artifact.rendered_page.model_copy(
                update={"image_sha256": sha256_file(image_path)}
            )
        }
    )
    JsonVisualEnhancementStore(private_root).save(artifact)
    return item, VisualAdjudicationService(private_root)


def _event(
    *,
    action: VisualAdjudicationAction = VisualAdjudicationAction.APPROVED,
    notes: tuple[str, ...] = (),
    artifact_sha256: str = "c" * 64,
) -> VisualAdjudicationEvent:
    event_id = build_visual_review_event_id(
        queue_item_id=QUEUE_ID,
        artifact_sha256=artifact_sha256,
        action=action,
        reviewer="Kai",
        notes=notes,
    )
    return VisualAdjudicationEvent(
        event_id=event_id,
        queue_item_id=QUEUE_ID,
        document_id=DOCUMENT_ID,
        page_number=1,
        action=action,
        reviewer="Kai",
        reviewed_at=NOW,
        notes=list(notes),
        artifact_private_path=("visual_enhancements/pdf/document_demo_001/page_0001.json"),
        artifact_sha256=artifact_sha256,
    )


def test_event_identity_is_deterministic_and_ignores_outer_whitespace() -> None:
    first = build_visual_review_event_id(
        queue_item_id=QUEUE_ID,
        artifact_sha256="c" * 64,
        action=VisualAdjudicationAction.APPROVED,
        reviewer=" Kai ",
        notes=[" looks correct "],
    )
    second = build_visual_review_event_id(
        queue_item_id=QUEUE_ID,
        artifact_sha256="C" * 64,
        action=VisualAdjudicationAction.APPROVED,
        reviewer="kai",
        notes=["looks   correct"],
    )
    assert first == second


def test_decisive_negative_actions_and_notes_require_notes() -> None:
    for action in (
        VisualAdjudicationAction.REJECTED,
        VisualAdjudicationAction.CORRECTION_REQUESTED,
        VisualAdjudicationAction.NOTE_ADDED,
    ):
        with pytest.raises(ValidationError, match="requires at least one note"):
            _event(action=action)


def test_store_is_private_atomic_and_rejects_duplicates(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    store = JsonVisualAdjudicationStore(private_root)
    event = _event()

    persisted, created = store.append(event)
    assert created is True
    assert persisted == event
    assert store.jsonl_path.is_file()
    assert store.csv_path.is_file()
    assert store.load() == (event,)

    repeated, created = store.append(
        event.model_copy(update={"reviewed_at": datetime(2026, 8, 4, tzinfo=UTC)})
    )
    assert created is False
    assert repeated == event
    assert store.load() == (event,)

    with pytest.raises(ValueError, match="unique"):
        store.save([event, event])
    with pytest.raises(ValueError, match="under private_root"):
        JsonVisualAdjudicationStore(
            private_root,
            ledger_root=tmp_path / "public",
        )


def test_store_rejects_corrupted_ledger(tmp_path: Path) -> None:
    store = JsonVisualAdjudicationStore(tmp_path / "private")
    store.ledger_root.mkdir(parents=True)
    store.jsonl_path.write_text("{broken\n", encoding="utf-8")
    with pytest.raises(VisualAdjudicationLedgerCorruptedError, match="line 1"):
        store.load()


def test_approve_updates_queue_and_is_idempotent(tmp_path: Path) -> None:
    item, service = _prepare(tmp_path / "private")

    first = service.apply_action(
        item.queue_item_id,
        action=VisualAdjudicationAction.APPROVED,
        reviewer="Kai",
        notes=["Compared with the source page."],
    )
    second = service.apply_action(
        item.queue_item_id,
        action=VisualAdjudicationAction.APPROVED,
        reviewer="Kai",
        notes=["Compared with the source page."],
    )

    assert first.event_created is True
    assert second.event_created is False
    assert second.event.event_id == first.event.event_id
    assert first.queue_status is VisualReviewStatus.APPROVED
    assert first.effective_review.state is EffectiveVisualReviewState.APPROVED
    assert len(JsonVisualAdjudicationStore(tmp_path / "private").load()) == 1


@pytest.mark.parametrize(
    ("action", "expected_status", "expected_state"),
    [
        (
            VisualAdjudicationAction.REJECTED,
            VisualReviewStatus.REJECTED,
            EffectiveVisualReviewState.REJECTED,
        ),
        (
            VisualAdjudicationAction.CORRECTION_REQUESTED,
            VisualReviewStatus.CORRECTION_REQUESTED,
            EffectiveVisualReviewState.CORRECTION_REQUESTED,
        ),
    ],
)
def test_negative_decisions_update_queue(
    tmp_path: Path,
    action: VisualAdjudicationAction,
    expected_status: VisualReviewStatus,
    expected_state: EffectiveVisualReviewState,
) -> None:
    item, service = _prepare(tmp_path / "private")
    result = service.apply_action(
        item.queue_item_id,
        action=action,
        reviewer="Kai",
        notes=["The formula requires another visual pass."],
    )
    assert result.queue_status is expected_status
    assert result.effective_review.state is expected_state


def test_note_does_not_replace_current_decision_or_queue_status(tmp_path: Path) -> None:
    item, service = _prepare(tmp_path / "private")
    service.apply_action(
        item.queue_item_id,
        action=VisualAdjudicationAction.APPROVED,
        reviewer="Kai",
    )
    result = service.apply_action(
        item.queue_item_id,
        action=VisualAdjudicationAction.NOTE_ADDED,
        reviewer="Kai",
        notes=["Rechecked the small subscript."],
    )
    assert result.queue_status is VisualReviewStatus.APPROVED
    assert result.effective_review.state is EffectiveVisualReviewState.APPROVED
    assert result.effective_review.history_count == 2


def test_latest_decisive_event_for_current_hash_wins(tmp_path: Path) -> None:
    item, service = _prepare(tmp_path / "private")
    service.apply_action(
        item.queue_item_id,
        action=VisualAdjudicationAction.APPROVED,
        reviewer="Kai",
    )
    result = service.apply_action(
        item.queue_item_id,
        action=VisualAdjudicationAction.REJECTED,
        reviewer="Kai",
        notes=["A value was transcribed incorrectly."],
    )
    assert result.effective_review.state is EffectiveVisualReviewState.REJECTED
    assert result.queue_status is VisualReviewStatus.REJECTED


def test_changed_artifact_bytes_make_old_decision_stale(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    item, service = _prepare(private_root)
    approved = service.apply_action(
        item.queue_item_id,
        action=VisualAdjudicationAction.APPROVED,
        reviewer="Kai",
    )

    store = JsonVisualEnhancementStore(private_root)
    existing = store.get(item.document_id, item.page_number)
    store.save(
        existing.model_copy(
            update={
                "result": existing.result.model_copy(
                    update={"visual_summary": "Changed but still schema-valid."}
                )
            }
        ),
        overwrite=True,
    )
    detail = service.show(item.queue_item_id)
    assert detail.artifact_sha256 != approved.event.artifact_sha256
    assert detail.effective_review.state is EffectiveVisualReviewState.STALE

    renewed = service.apply_action(
        item.queue_item_id,
        action=VisualAdjudicationAction.CORRECTION_REQUESTED,
        reviewer="Kai",
        notes=["Review the regenerated artifact."],
    )
    assert renewed.effective_review.state is (EffectiveVisualReviewState.CORRECTION_REQUESTED)


def test_artifact_identity_mismatch_is_rejected(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    item, service = _prepare(private_root)
    mismatched = _artifact(item).model_copy(
        update={
            "source_file_sha256": "d" * 64,
            "rendered_page": _artifact(item).rendered_page.model_copy(
                update={"source_file_sha256": "d" * 64}
            ),
        }
    )
    JsonVisualEnhancementStore(private_root).save(mismatched, overwrite=True)

    with pytest.raises(
        VisualAdjudicationArtifactMismatchError,
        match="source hash",
    ):
        service.show(item.queue_item_id)


def test_adjudicated_queue_states_are_not_selected_for_model_calls(
    tmp_path: Path,
) -> None:
    item = _queue_item(tmp_path / "private")
    for status in (
        VisualReviewStatus.APPROVED,
        VisualReviewStatus.REJECTED,
        VisualReviewStatus.CORRECTION_REQUESTED,
    ):
        assert (
            select_visual_review_items(
                [item.model_copy(update={"status": status})],
                max_pages=1,
            )
            == ()
        )


def test_list_show_and_cli_json_output(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    private_root = tmp_path / "private"
    item, service = _prepare(private_root)

    rows = service.list_items()
    assert rows[0].queue_item_id == item.queue_item_id
    assert rows[0].effective_state is EffectiveVisualReviewState.UNREVIEWED
    detail = service.show(item.queue_item_id, excerpt_chars=20)
    assert len(detail.extraction_text_excerpt) <= 20
    assert detail.latex_blocks == ["x^2+y^2=1"]

    exit_code = main(
        [
            "--private-root",
            str(private_root),
            "list",
            "--json",
        ]
    )
    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload[0]["queue_item_id"] == item.queue_item_id


def test_repeated_action_repairs_queue_without_duplicate_event(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    item, service = _prepare(private_root)
    first = service.apply_action(
        item.queue_item_id,
        action=VisualAdjudicationAction.APPROVED,
        reviewer="Kai",
    )

    queue_store = JsonVisualReviewQueueStore(private_root)
    queue_store.save(
        [queue_store.load()[0].model_copy(update={"status": VisualReviewStatus.NEEDS_REVIEW})]
    )
    repaired = service.apply_action(
        item.queue_item_id,
        action=VisualAdjudicationAction.APPROVED,
        reviewer="Kai",
    )

    assert first.event_created is True
    assert repaired.event_created is False
    assert repaired.queue_status is VisualReviewStatus.APPROVED
    assert len(JsonVisualAdjudicationStore(private_root).load()) == 1
