"""Tests for promotion-aware page resolution before paper segmentation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest
from segmentation_test_helpers import make_extraction

from cumcm_agent.ingestion import paper_segmentation_cli
from cumcm_agent.ingestion.extraction_schemas import PdfPageStatus
from cumcm_agent.ingestion.extraction_store import JsonPdfExtractionStore
from cumcm_agent.ingestion.hashing import sha256_file
from cumcm_agent.ingestion.paper_segmentation import PaperStructureSegmenter
from cumcm_agent.ingestion.promotion_aware_segmentation_schemas import (
    SegmentationPageTextSource,
    sha256_text,
)
from cumcm_agent.ingestion.promotion_aware_segmentation_service import (
    PromotionArtifact,
    PromotionAwareSegmentationResolver,
    ResolvedSegmentationInput,
)
from cumcm_agent.ingestion.promotion_aware_segmentation_store import (
    JsonPromotionAwareSegmentationInputStore,
)
from cumcm_agent.ingestion.segmentation_store import JsonPaperSegmentationStore


@dataclass(frozen=True)
class FakePromotion:
    promotion_id: str
    document_id: str
    page_number: int
    source_file_sha256: str
    extraction_artifact_sha256: str
    original_text: str
    visual_artifact_sha256: str
    approval_event_id: str
    promoted_markdown: str
    promoted_markdown_sha256: str


class FakePromotionStore:
    def __init__(
        self,
        artifact: FakePromotion | None = None,
        *,
        error: Exception | None = None,
    ) -> None:
        self.artifact = artifact
        self.error = error

    def exists(self, document_id: str, page_number: int) -> bool:
        return self.artifact is not None and (
            self.artifact.document_id,
            self.artifact.page_number,
        ) == (document_id, page_number)

    def get(self, document_id: str, page_number: int) -> FakePromotion:
        if self.error is not None:
            raise self.error
        if not self.exists(document_id, page_number) or self.artifact is None:
            raise FileNotFoundError((document_id, page_number))
        return self.artifact


class FakePromotionValidator:
    def __init__(self, current_ids: set[str]) -> None:
        self.current_ids = current_ids

    def is_current(self, artifact: PromotionArtifact) -> bool:
        return artifact.promotion_id in self.current_ids


class StaticResolver:
    def __init__(self, resolved: ResolvedSegmentationInput) -> None:
        self.resolved = resolved

    def resolve(self, *_args: object, **_kwargs: object) -> ResolvedSegmentationInput:
        return self.resolved


def save_extraction(private_root: Path, extraction) -> str:
    store = JsonPdfExtractionStore(private_root)
    path = store.save(extraction)
    return sha256_file(path)


def make_promotion(
    extraction,
    *,
    extraction_hash: str,
    page_number: int = 2,
    promoted_text: str = "2 模型建立\n已审核公式 $x=1$。",
    identity_character: str = "b",
) -> FakePromotion:
    page = extraction.pages[page_number - 1]
    return FakePromotion(
        promotion_id="visual_promotion_" + identity_character * 64,
        document_id=extraction.document_id,
        page_number=page_number,
        source_file_sha256=extraction.source_file_sha256,
        extraction_artifact_sha256=extraction_hash,
        original_text=page.text,
        visual_artifact_sha256="c" * 64,
        approval_event_id="visual_review_" + "d" * 64,
        promoted_markdown=promoted_text,
        promoted_markdown_sha256=sha256_text(promoted_text),
    )


def make_resolver(
    private_root: Path,
    artifact: FakePromotion | None,
    *,
    current: bool = True,
    error: Exception | None = None,
) -> PromotionAwareSegmentationResolver:
    current_ids = {artifact.promotion_id} if artifact is not None and current else set()
    return PromotionAwareSegmentationResolver(
        private_root,
        promotion_store=FakePromotionStore(artifact, error=error),
        promotion_validator=FakePromotionValidator(current_ids),
    )


def two_page_extraction():
    return make_extraction(
        [
            "示例论文\n1 问题分析\n普通页面正文。",
            "乱码页面 �",
        ],
        statuses=[PdfPageStatus.TEXT, PdfPageStatus.SPARSE_TEXT],
    )


def test_disabled_promotions_preserve_ordinary_extraction(tmp_path: Path) -> None:
    extraction = two_page_extraction()
    save_extraction(tmp_path, extraction)
    resolved = make_resolver(tmp_path, None).resolve(
        extraction,
        use_approved_visual_promotions=False,
    )
    assert resolved.extraction == extraction
    assert resolved.manifest.promoted_page_count == 0
    assert all(
        row.source is SegmentationPageTextSource.ORDINARY_EXTRACTION
        for row in resolved.manifest.page_sources
    )


def test_current_promotion_replaces_only_target_page(tmp_path: Path) -> None:
    extraction = two_page_extraction()
    extraction_hash = save_extraction(tmp_path, extraction)
    artifact = make_promotion(extraction, extraction_hash=extraction_hash)
    resolved = make_resolver(tmp_path, artifact).resolve(extraction)
    assert resolved.extraction.pages[0].text == extraction.pages[0].text
    assert resolved.extraction.pages[1].text == artifact.promoted_markdown
    assert resolved.extraction.pages[1].status is PdfPageStatus.TEXT
    assert resolved.manifest.promoted_page_count == 1
    assert (
        resolved.manifest.page_sources[1].source
        is SegmentationPageTextSource.APPROVED_VISUAL_PROMOTION
    )


def test_stale_promotion_falls_back_to_extraction_with_warning(tmp_path: Path) -> None:
    extraction = two_page_extraction()
    extraction_hash = save_extraction(tmp_path, extraction)
    artifact = make_promotion(extraction, extraction_hash=extraction_hash)
    resolved = make_resolver(tmp_path, artifact, current=False).resolve(extraction)
    assert resolved.extraction.pages[1].text == extraction.pages[1].text
    assert resolved.manifest.promoted_page_count == 0
    assert resolved.manifest.ignored_promotion_count == 1
    assert "stale or no longer approved" in resolved.manifest.warnings[0]


def test_mismatched_extraction_hash_is_rejected_even_if_validator_accepts(
    tmp_path: Path,
) -> None:
    extraction = two_page_extraction()
    save_extraction(tmp_path, extraction)
    artifact = make_promotion(extraction, extraction_hash="e" * 64)
    resolved = make_resolver(tmp_path, artifact).resolve(extraction)
    assert resolved.manifest.promoted_page_count == 0
    assert resolved.manifest.ignored_promotion_count == 1
    assert "extraction artifact fingerprint" in resolved.manifest.warnings[0]


def test_unreadable_promotion_falls_back_without_aborting_document(tmp_path: Path) -> None:
    extraction = two_page_extraction()
    extraction_hash = save_extraction(tmp_path, extraction)
    artifact = make_promotion(extraction, extraction_hash=extraction_hash)
    resolved = make_resolver(
        tmp_path,
        artifact,
        error=ValueError("corrupted JSON"),
    ).resolve(extraction)
    assert resolved.extraction.pages[1].text == extraction.pages[1].text
    assert resolved.manifest.ignored_promotion_count == 1
    assert "could not be validated" in resolved.manifest.warnings[0]


def test_metrics_are_recomputed_after_sparse_page_promotion(tmp_path: Path) -> None:
    extraction = two_page_extraction()
    extraction_hash = save_extraction(tmp_path, extraction)
    artifact = make_promotion(extraction, extraction_hash=extraction_hash)
    resolved = make_resolver(tmp_path, artifact).resolve(extraction)
    assert resolved.extraction.metrics.text_page_count == 2
    assert resolved.extraction.metrics.sparse_text_page_count == 0
    assert resolved.extraction.metrics.total_characters == sum(
        page.character_count for page in resolved.extraction.pages
    )


def test_manifest_identity_is_deterministic(tmp_path: Path) -> None:
    extraction = two_page_extraction()
    extraction_hash = save_extraction(tmp_path, extraction)
    artifact = make_promotion(extraction, extraction_hash=extraction_hash)
    resolver = make_resolver(tmp_path, artifact)
    first = resolver.resolve(extraction)
    second = resolver.resolve(extraction)
    assert first.manifest.manifest_id == second.manifest.manifest_id
    assert first.manifest.resolved_extraction_sha256 == PaperStructureSegmenter.extraction_sha256(
        first.extraction
    )


def test_manifest_identity_changes_when_promoted_text_changes(tmp_path: Path) -> None:
    extraction = two_page_extraction()
    extraction_hash = save_extraction(tmp_path, extraction)
    first_artifact = make_promotion(extraction, extraction_hash=extraction_hash)
    second_artifact = make_promotion(
        extraction,
        extraction_hash=extraction_hash,
        promoted_text="2 模型建立\n新的审核公式 $x=2$。",
        identity_character="e",
    )
    first = make_resolver(tmp_path, first_artifact).resolve(extraction)
    second = make_resolver(tmp_path, second_artifact).resolve(extraction)
    assert first.manifest.manifest_id != second.manifest.manifest_id
    assert first.manifest.resolved_extraction_sha256 != second.manifest.resolved_extraction_sha256


def test_manifest_store_round_trip_list_and_delete(tmp_path: Path) -> None:
    extraction = two_page_extraction()
    extraction_hash = save_extraction(tmp_path, extraction)
    artifact = make_promotion(extraction, extraction_hash=extraction_hash)
    manifest = make_resolver(tmp_path, artifact).resolve(extraction).manifest
    store = JsonPromotionAwareSegmentationInputStore(tmp_path)
    path = store.save(manifest)
    assert path.read_bytes().endswith(b"\n")
    assert store.get(extraction.document_id) == manifest
    assert store.list_results() == (manifest,)
    store.delete(extraction.document_id)
    assert store.exists(extraction.document_id) is False


def test_cli_dry_run_does_not_write_segmentation(tmp_path: Path) -> None:
    extraction = two_page_extraction()
    save_extraction(tmp_path, extraction)
    exit_code = paper_segmentation_cli.main(
        [
            "--private-root",
            str(tmp_path),
            "--document-id",
            extraction.document_id,
            "--dry-run",
        ]
    )
    assert exit_code == 0
    assert JsonPaperSegmentationStore(tmp_path).exists(extraction.document_id) is False
    assert (
        JsonPromotionAwareSegmentationInputStore(tmp_path).exists(extraction.document_id) is False
    )


def test_cli_writes_promoted_segmentation_then_reuses_identical_input(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    extraction = two_page_extraction()
    extraction_hash = save_extraction(tmp_path, extraction)
    artifact = make_promotion(extraction, extraction_hash=extraction_hash)
    resolved = make_resolver(tmp_path, artifact).resolve(extraction)
    monkeypatch.setattr(
        paper_segmentation_cli,
        "PromotionAwareSegmentationResolver",
        lambda *_args, **_kwargs: StaticResolver(resolved),
    )
    arguments = [
        "--private-root",
        str(tmp_path),
        "--document-id",
        extraction.document_id,
        "--use-approved-visual-promotions",
    ]
    assert paper_segmentation_cli.main([*arguments, "--overwrite"]) == 0
    result = JsonPaperSegmentationStore(tmp_path).get(extraction.document_id)
    combined = "\n".join(chunk.text for chunk in result.chunks)
    assert "已审核公式" in combined
    assert "乱码页面" not in combined
    stored_manifest = JsonPromotionAwareSegmentationInputStore(tmp_path).get(extraction.document_id)
    assert stored_manifest.manifest_id == resolved.manifest.manifest_id
    assert paper_segmentation_cli.main(arguments) == 0
