"""Command-line entry point for deterministic PDF visual-review queues."""

from __future__ import annotations

import argparse
from pathlib import Path

from cumcm_agent.ingestion.visual_review_queue import VisualReviewQueueGenerator


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser."""

    parser = argparse.ArgumentParser(
        description="Generate or merge the private page-level visual-review queue.",
    )
    parser.add_argument(
        "--private-root",
        type=Path,
        default=Path("data/private"),
        help="Private root containing registry and extraction artifacts.",
    )
    parser.add_argument(
        "--document-id",
        action="append",
        dest="document_ids",
        help="Optional document ID to scan. Repeat to select multiple documents.",
    )
    parser.add_argument(
        "--exclude-empty-pages",
        action="store_true",
        help="Do not record pages classified as empty.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Generate the queue and print a concise deterministic summary."""

    args = build_parser().parse_args(argv)
    document_ids = tuple(args.document_ids) if args.document_ids else None
    summary, jsonl_path, csv_path = VisualReviewQueueGenerator(args.private_root).generate(
        document_ids=document_ids,
        include_empty_pages=not args.exclude_empty_pages,
    )
    print(f"Selected documents: {summary.selected_document_count}")
    print(f"Active candidates: {summary.active_candidate_count}")
    print(f"Queue items: {summary.queue_item_count}")
    print(
        "Merge: "
        f"{summary.added_count} added, "
        f"{summary.refreshed_count} refreshed, "
        f"{summary.reused_count} reused, "
        f"{summary.resolved_count} resolved"
    )
    print(f"JSONL: {jsonl_path}")
    print(f"CSV:   {csv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
