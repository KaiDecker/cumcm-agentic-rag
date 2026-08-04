"""Command-line entry point for private PDF paper segmentation."""

from __future__ import annotations

import argparse
from pathlib import Path

from cumcm_agent.ingestion.extraction_store import JsonPdfExtractionStore
from cumcm_agent.ingestion.paper_segmentation import PaperStructureSegmenter
from cumcm_agent.ingestion.promotion_aware_segmentation_schemas import (
    PromotionAwareSegmentationInputManifest,
)
from cumcm_agent.ingestion.promotion_aware_segmentation_service import (
    PromotionAwareSegmentationResolver,
)
from cumcm_agent.ingestion.promotion_aware_segmentation_store import (
    JsonPromotionAwareSegmentationInputStore,
)
from cumcm_agent.ingestion.segmentation_schemas import PaperSegmentationPolicy
from cumcm_agent.ingestion.segmentation_store import JsonPaperSegmentationStore


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser."""

    parser = argparse.ArgumentParser(
        description="Segment page-aware PDF text into structural evidence chunks.",
    )
    parser.add_argument(
        "--private-root",
        type=Path,
        default=Path("data/private"),
        help="Private root containing extraction and segmentation artifacts.",
    )
    parser.add_argument(
        "--document-id",
        action="append",
        dest="document_ids",
        help="Optional document ID to segment. Repeat to select multiple documents.",
    )
    parser.add_argument("--max-chunk-characters", type=int, default=1800)
    parser.add_argument("--min-chunk-characters", type=int, default=300)
    parser.add_argument("--overlap-characters", type=int, default=180)
    parser.add_argument(
        "--exclude-sparse-text-pages",
        action="store_true",
        help="Ignore pages classified as sparse_text by the PDF extractor.",
    )
    parser.add_argument(
        "--use-approved-visual-promotions",
        action="store_true",
        help=(
            "Resolve each page from current approved promoted text when available, "
            "otherwise use ordinary extraction."
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Resolve and segment in memory without writing or replacing artifacts.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace existing artifacts, including stale or differently configured ones.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Segment selected extraction artifacts and print a concise batch summary."""

    args = build_parser().parse_args(argv)
    policy = PaperSegmentationPolicy(
        max_chunk_characters=args.max_chunk_characters,
        min_chunk_characters=args.min_chunk_characters,
        overlap_characters=args.overlap_characters,
        include_sparse_text_pages=not args.exclude_sparse_text_pages,
    )
    extraction_store = JsonPdfExtractionStore(args.private_root)
    segmentation_store = JsonPaperSegmentationStore(args.private_root)
    input_store = JsonPromotionAwareSegmentationInputStore(args.private_root)
    segmenter = PaperStructureSegmenter(policy=policy)
    resolver = (
        PromotionAwareSegmentationResolver(
            args.private_root,
            extraction_store=extraction_store,
        )
        if args.use_approved_visual_promotions
        else None
    )
    if args.document_ids:
        selected = tuple(
            extraction_store.get(document_id) for document_id in sorted(set(args.document_ids))
        )
    else:
        selected = extraction_store.list_results()

    planned = 0
    created = 0
    reused = 0
    failed = 0
    promoted_pages = 0
    ignored_promotions = 0

    for extraction in selected:
        try:
            manifest: PromotionAwareSegmentationInputManifest | None = None
            segmentation_input = extraction
            if resolver is not None:
                resolved = resolver.resolve(
                    extraction,
                    use_approved_visual_promotions=True,
                )
                manifest = resolved.manifest
                segmentation_input = resolved.extraction
                promoted_pages += manifest.promoted_page_count
                ignored_promotions += manifest.ignored_promotion_count

            result = segmenter.segment(segmentation_input)
            source_detail = (
                f", {manifest.promoted_page_count} promoted page(s), "
                f"{manifest.ignored_promotion_count} ignored promotion(s)"
                if manifest is not None
                else ""
            )
            if args.dry_run:
                planned += 1
                print(
                    f"PLAN    {extraction.document_id}: "
                    f"{result.metrics.section_count} sections, "
                    f"{result.metrics.chunk_count} chunks{source_detail}"
                )
                continue

            if segmentation_store.exists(extraction.document_id) and not args.overwrite:
                existing = segmentation_store.get(extraction.document_id)
                manifest_matches = True
                if manifest is not None:
                    manifest_matches = input_store.exists(extraction.document_id) and (
                        input_store.get(extraction.document_id).manifest_id == manifest.manifest_id
                    )
                if (
                    existing.source_extraction_sha256 == result.source_extraction_sha256
                    and existing.policy == result.policy
                    and manifest_matches
                ):
                    reused += 1
                    print(f"REUSED  {extraction.document_id}{source_detail}")
                    continue
                raise FileExistsError(
                    "existing segmentation or page-source manifest is stale or uses a "
                    "different policy; rerun with --overwrite"
                )

            if manifest is not None:
                input_store.save(manifest, overwrite=args.overwrite)
            path = segmentation_store.save(result, overwrite=args.overwrite)
            created += 1
            print(
                f"CREATED {extraction.document_id}: "
                f"{result.metrics.section_count} sections, "
                f"{result.metrics.chunk_count} chunks{source_detail} -> {path}"
            )
        except Exception as exc:
            failed += 1
            print(f"FAILED  {extraction.document_id}: {type(exc).__name__}: {exc}")

    print(f"Mode: {'dry-run' if args.dry_run else 'execute'}")
    print(
        "Page source mode: "
        + (
            "current approved promotions with extraction fallback"
            if args.use_approved_visual_promotions
            else "ordinary extraction only"
        )
    )
    print(f"Selected: {len(selected)}")
    print(f"Planned: {planned}")
    print(f"Created: {created}")
    print(f"Reused: {reused}")
    print(f"Promoted pages used: {promoted_pages}")
    print(f"Ignored promotions: {ignored_promotions}")
    print(f"Failed: {failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
