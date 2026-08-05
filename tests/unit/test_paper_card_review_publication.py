from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest

from cumcm_agent.cards.draft_generation_schemas import (
    PaperCardDraftArtifact,
    build_card_draft_id,
    sha256_card_payload,
)
from cumcm_agent.cards.draft_generation_store import JsonPaperCardDraftStore
from cumcm_agent.cards.enums import (
    EvidenceLevel,
    MethodRole,
    PaperKind,
    ReviewStatus,
    SourceType,
)
from cumcm_agent.cards.review_publication_exceptions import (
    PaperCardPublicationError,
    PaperCardReviewDecisionError,
)
from cumcm_agent.cards.review_publication_schemas import (
    CardDecisionSource,
    CardReviewAction,
    CardReviewState,
    PublicationWriteAction,
)
from cumcm_agent.cards.review_publication_service import (
    PaperCardReviewPublicationService,
)
from cumcm_agent.cards.schemas import (
    CompetitionMetadata,
    EvidenceLocation,
    MethodMention,
    PaperCard,
    PaperSource,
)
from cumcm_agent.ingestion.extraction_schemas import PdfPageStatus
from cumcm_agent.ingestion.hashing import sha256_file
from cumcm_agent.ingestion.promotion_aware_segmentation_schemas import (
    PromotionAwareSegmentationInputManifest,
    SegmentationPageTextSelection,
    SegmentationPageTextSource,
    build_segmentation_input_id,
)
from cumcm_agent.ingestion.segmentation_schemas import (
    PaperEvidenceChunk,
    PaperSection,
    PaperSectionType,
    PaperSegmentationMetrics,
    PaperSegmentationPolicy,
    PaperSegmentationResult,
    PaperTextFragment,
    SectionClassificationMethod,
)
from cumcm_agent.llm.schemas import LlmProviderName

HASH_A = "a" * 64
HASH_B = "b" * 64
HASH_C = "c" * 64
NOW = datetime(2026, 8, 5, tzinfo=UTC)


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _segmentation() -> PaperSegmentationResult:
    texts = [
        (PaperSectionType.TITLE, "Demo optimization paper", 1),
        (
            PaperSectionType.MODEL_ESTABLISHMENT,
            "A linear programming model minimizes total cost.",
            5,
        ),
        (
            PaperSectionType.MODEL_VALIDATION,
            "Sensitivity analysis validates the result.",
            8,
        ),
    ]
    chunks: list[PaperEvidenceChunk] = []
    sections: list[PaperSection] = []
    for sequence, (section_type, text, page) in enumerate(texts, start=1):
        section_id = f"section_demo_{sequence:04d}"
        chunk_id = f"chunk_demo_{sequence:04d}"
        fragment = PaperTextFragment(
            page_number=page,
            text=text,
            character_count=len(text),
        )
        chunk = PaperEvidenceChunk(
            chunk_id=chunk_id,
            document_id="document_demo",
            sequence=sequence,
            section_id=section_id,
            section_type=section_type,
            section_title=section_type.value,
            heading_level=1,
            page_start=page,
            page_end=page,
            page_numbers=[page],
            fragments=[fragment],
            text=text,
            character_count=len(text),
            content_sha256=_sha256_text(text),
        )
        chunks.append(chunk)
        sections.append(
            PaperSection(
                section_id=section_id,
                sequence=sequence,
                section_type=section_type,
                title=section_type.value,
                heading_level=1,
                classification_method=SectionClassificationMethod.RULE,
                page_start=page,
                page_end=page,
                chunk_ids=[chunk_id],
                character_count=len(text),
            )
        )
    total = sum(chunk.character_count for chunk in chunks)
    return PaperSegmentationResult(
        document_id="document_demo",
        source_file_sha256=HASH_A,
        source_extraction_sha256=HASH_B,
        policy=PaperSegmentationPolicy(),
        metrics=PaperSegmentationMetrics(
            source_page_count=8,
            readable_page_count=8,
            omitted_line_count=0,
            repeated_margin_line_count=0,
            detected_heading_count=3,
            section_count=3,
            chunk_count=3,
            source_character_count=total,
            normalized_character_count=total,
            chunk_character_count=total,
        ),
        sections=sections,
        chunks=chunks,
        segmented_at=NOW,
    )


def _manifest() -> PromotionAwareSegmentationInputManifest:
    selections = [
        SegmentationPageTextSelection(
            page_number=page_number,
            source=SegmentationPageTextSource.ORDINARY_EXTRACTION,
            original_status=PdfPageStatus.TEXT,
            resolved_status=PdfPageStatus.TEXT,
            character_count=10,
            content_sha256=HASH_C,
        )
        for page_number in range(1, 9)
    ]
    manifest_id = build_segmentation_input_id(
        document_id="document_demo",
        extraction_artifact_sha256=HASH_C,
        resolved_extraction_sha256=HASH_B,
        use_approved_visual_promotions=True,
        page_sources=selections,
        warnings=[],
    )
    return PromotionAwareSegmentationInputManifest(
        manifest_id=manifest_id,
        document_id="document_demo",
        source_file_sha256=HASH_A,
        extraction_artifact_path="extracted_text/pdf/document_demo.json",
        extraction_artifact_sha256=HASH_C,
        resolved_extraction_sha256=HASH_B,
        use_approved_visual_promotions=True,
        page_count=8,
        promoted_page_count=0,
        ignored_promotion_count=0,
        page_sources=selections,
        created_at=NOW,
    )


def _card(*, anchored: bool = True) -> PaperCard:
    source = PaperSource(
        source_id="source_demo",
        source_type=SourceType.UPLOADED_PDF,
        evidence_level=EvidenceLevel.FULLTEXT,
        local_document_id="document_demo",
        file_sha256=HASH_A,
        retrieved_at=NOW,
    )
    evidence = (
        [
            EvidenceLocation(
                source_id="source_demo",
                page_start=5,
                page_end=5,
                section="model_establishment",
                source_anchor="chunk_demo_0002",
            )
        ]
        if anchored
        else []
    )
    return PaperCard(
        card_id="paper_demo",
        paper_kind=PaperKind.COMPETITION_SOLUTION,
        title="Demo optimization paper",
        authors=["Example Author"],
        publication_year=2024,
        sources=[source],
        summary="The paper builds and validates an optimization model.",
        keywords=["optimization"],
        problem_types=["resource allocation"],
        task_types=["optimization"],
        problem_context="Allocate limited resources.",
        research_objective="Minimize total cost.",
        model_chain=["linear programming", "sensitivity analysis"],
        methods_used=[
            MethodMention(
                mention_id="mention_demo",
                name="Linear programming",
                role=MethodRole.CORE_MODEL,
                used_for="Minimizing total cost",
                evidence_locations=evidence,
                confidence=0.9,
            )
        ],
        data_requirements=["cost data"],
        assumptions=["linearity"],
        actual_validation=["sensitivity analysis"],
        reusable_parts=["objective-function design"],
        competition=CompetitionMetadata(
            contest_name="Demo Contest",
            problem_code="A",
            paper_code="D001",
            subquestions=["Build the model"],
        ),
        review_status=ReviewStatus.DRAFT,
        created_at=NOW,
        updated_at=NOW,
    )


def _draft(
    segmentation_hash: str,
    manifest_id: str,
    *,
    warnings: list[str] | None = None,
    anchored: bool = True,
) -> PaperCardDraftArtifact:
    card = _card(anchored=anchored)
    included = ["chunk_demo_0001", "chunk_demo_0002", "chunk_demo_0003"]
    generation_hash = HASH_C
    draft_id = build_card_draft_id(
        document_id="document_demo",
        segmentation_artifact_sha256=segmentation_hash,
        segmentation_input_manifest_id=manifest_id,
        prompt_version="paper-card-draft-v1",
        provider=LlmProviderName.FAKE,
        model="fake-model",
        max_input_characters=120_000,
        max_output_tokens=8_192,
        included_chunk_ids=included,
        generation_input_sha256=generation_hash,
    )
    return PaperCardDraftArtifact(
        draft_id=draft_id,
        document_id="document_demo",
        card=card,
        card_payload_sha256=sha256_card_payload(card),
        segmentation_artifact_path="segmented_text/pdf/document_demo.json",
        segmentation_artifact_sha256=segmentation_hash,
        segmentation_source_extraction_sha256=HASH_B,
        segmentation_input_manifest_path="segmentation_inputs/pdf/document_demo.json",
        segmentation_input_manifest_id=manifest_id,
        promoted_page_count=0,
        prompt_version="paper-card-draft-v1",
        generation_input_sha256=generation_hash,
        max_input_characters=120_000,
        max_output_tokens=8_192,
        included_chunk_ids=included,
        omitted_chunk_count=0,
        provider=LlmProviderName.FAKE,
        model="fake-model",
        provider_reported_model="fake-model",
        request_id=uuid4(),
        generated_at=NOW,
        warnings=warnings or [],
    )


def _service(
    tmp_path: Path,
    *,
    warnings: list[str] | None = None,
    anchored: bool = True,
) -> PaperCardReviewPublicationService:
    private_root = tmp_path / "private"
    segment_path = private_root / "segmented_text" / "pdf" / "document_demo.json"
    manifest_path = private_root / "segmentation_inputs" / "pdf" / "document_demo.json"
    segment_path.parent.mkdir(parents=True)
    manifest_path.parent.mkdir(parents=True)
    segmentation = _segmentation()
    manifest = _manifest()
    segment_path.write_text(segmentation.model_dump_json(indent=2) + "\n", encoding="utf-8")
    manifest_path.write_text(manifest.model_dump_json(indent=2) + "\n", encoding="utf-8")
    draft = _draft(
        sha256_file(segment_path),
        manifest.manifest_id,
        warnings=warnings,
        anchored=anchored,
    )
    JsonPaperCardDraftStore(private_root).save(draft)
    return PaperCardReviewPublicationService(
        private_root,
        card_root=tmp_path / "cards",
    )


def _approve(
    service: PaperCardReviewPublicationService,
    *,
    source: CardDecisionSource = CardDecisionSource.HUMAN,
) -> None:
    service.apply_action(
        "document_demo",
        action=CardReviewAction.APPROVED,
        reviewer="reviewer@example",
        notes=["Evidence and source anchors were checked."],
        decision_source=source,
        acknowledge_all_warnings=True,
    )


def test_inspect_verifies_current_sources(tmp_path: Path) -> None:
    service = _service(tmp_path)
    context = service.inspect("document_demo")

    assert context.verification.passed
    assert context.verification.risk_score == 0
    summary = service.summary("document_demo")
    assert summary.state is CardReviewState.UNREVIEWED
    assert not summary.published


def test_approval_requires_reason(tmp_path: Path) -> None:
    service = _service(tmp_path)

    with pytest.raises(PaperCardReviewDecisionError, match="at least one note"):
        service.apply_action(
            "document_demo",
            action=CardReviewAction.APPROVED,
            reviewer="reviewer@example",
        )


def test_approval_requires_warning_acknowledgement(tmp_path: Path) -> None:
    service = _service(tmp_path, warnings=["Review one uncertain formula."])

    with pytest.raises(PaperCardReviewDecisionError, match="acknowledge every"):
        service.apply_action(
            "document_demo",
            action=CardReviewAction.APPROVED,
            reviewer="reviewer@example",
            notes=["Checked the formula against the PDF."],
        )


def test_identical_review_action_is_idempotent(tmp_path: Path) -> None:
    service = _service(tmp_path)
    kwargs = {
        "action": CardReviewAction.APPROVED,
        "reviewer": "reviewer@example",
        "notes": ["Evidence and source anchors were checked."],
        "acknowledge_all_warnings": True,
    }

    first, first_created = service.apply_action("document_demo", **kwargs)
    second, second_created = service.apply_action("document_demo", **kwargs)

    assert first_created
    assert not second_created
    assert first == second
    assert len(service.review_store.list_events()) == 1


def test_missing_method_evidence_blocks_approval(tmp_path: Path) -> None:
    service = _service(tmp_path, anchored=False)

    with pytest.raises(PaperCardReviewDecisionError, match="failed deterministic"):
        _approve(service)


def test_replaced_draft_makes_old_approval_stale(tmp_path: Path) -> None:
    service = _service(tmp_path)
    _approve(service)
    draft = service.draft_store.get("document_demo")
    changed = draft.model_copy(update={"warnings": ["New warning after regeneration."]})
    service.draft_store.save(changed, overwrite=True)

    assert service.summary("document_demo").state is CardReviewState.STALE
    with pytest.raises(PaperCardPublicationError, match="no effective approval"):
        service.publish("document_demo")


def test_automated_verifier_cannot_publish(tmp_path: Path) -> None:
    service = _service(tmp_path)
    _approve(service, source=CardDecisionSource.AUTOMATED_VERIFIER)

    with pytest.raises(PaperCardPublicationError, match="cannot authorize"):
        service.publish("document_demo")


def test_publish_creates_public_card_and_private_record(tmp_path: Path) -> None:
    service = _service(tmp_path)
    _approve(service)

    result = service.publish("document_demo")

    assert result.action is PublicationWriteAction.CREATED
    assert result.card.review_status is ReviewStatus.PUBLISHED
    assert (tmp_path / "cards" / result.public_path).is_file()
    assert service.publication_store.artifact_path("document_demo").is_file()
    assert service.summary("document_demo").published


def test_unchanged_publication_is_reused(tmp_path: Path) -> None:
    service = _service(tmp_path)
    _approve(service)

    created = service.publish("document_demo")
    reused = service.publish("document_demo")

    assert created.action is PublicationWriteAction.CREATED
    assert reused.action is PublicationWriteAction.REUSED
    assert reused.record == created.record


def test_segmentation_change_after_approval_blocks_publish(tmp_path: Path) -> None:
    service = _service(tmp_path)
    _approve(service)
    segment_path = tmp_path / "private" / "segmented_text" / "pdf" / "document_demo.json"
    segment_path.write_text(segment_path.read_text(encoding="utf-8") + " ", encoding="utf-8")

    with pytest.raises(PaperCardPublicationError, match="failed publication verification"):
        service.publish("document_demo")
