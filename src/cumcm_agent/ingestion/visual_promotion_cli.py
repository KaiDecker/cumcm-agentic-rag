"""CLI for dry-running or writing approved visual-page promotions."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from cumcm_agent.ingestion.visual_promotion_exceptions import VisualPromotionError
from cumcm_agent.ingestion.visual_promotion_service import (
    ApprovedVisualPromotionService,
)


def build_parser() -> argparse.ArgumentParser:
    """Build the approved visual-promotion parser."""

    parser = argparse.ArgumentParser(
        description=(
            "Promote only fingerprint-matched, human-approved visual page evidence. "
            "No model is called."
        )
    )
    parser.add_argument(
        "--private-root",
        type=Path,
        default=Path("data/private"),
    )
    parser.add_argument("--queue-item-id", action="append", default=[])
    parser.add_argument("--document-id", action="append", default=[])
    parser.add_argument("--max-pages", type=int, default=25)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run one bounded promotion plan or execution."""

    args = build_parser().parse_args(argv)
    try:
        summary = ApprovedVisualPromotionService(args.private_root).run(
            queue_item_ids=set(args.queue_item_id) or None,
            document_ids=set(args.document_id) or None,
            max_pages=args.max_pages,
            execute=args.execute,
        )
        if args.json:
            print(
                json.dumps(
                    summary.model_dump(mode="json"),
                    ensure_ascii=False,
                    indent=2,
                )
            )
        else:
            print("Mode: " + ("execute" if summary.execute else "dry-run"))
            print(f"Selected pages: {summary.selected_count}")
            print(f"Eligible pages: {summary.eligible_count}")
            for candidate in summary.candidates:
                print(
                    f"  {candidate.queue_item_id} "
                    f"provider={candidate.provider.value} "
                    f"model={candidate.model} "
                    f"hash={candidate.visual_artifact_sha256[:12]}"
                )
                print(f"    output: {candidate.output_private_path}")
            if summary.execute:
                print(f"Promoted: {summary.promoted_count}")
                print(f"Replaced: {summary.replaced_count}")
                print(f"Reused: {summary.reused_count}")
            else:
                print("Dry run only. Re-run with --execute to write promoted pages.")
            print(f"Failed: {summary.failed_count}")
            for failure in summary.failure_messages:
                print(f"  Failure: {failure}")
        return 1 if summary.failed_count else 0
    except (VisualPromotionError, ValidationError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
