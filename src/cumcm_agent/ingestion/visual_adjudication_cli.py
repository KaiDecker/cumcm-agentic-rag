"""CLI for auditable human review of visual-enhancement artifacts."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pydantic import BaseModel, ValidationError

from cumcm_agent.ingestion.visual_adjudication_exceptions import (
    VisualAdjudicationError,
)
from cumcm_agent.ingestion.visual_adjudication_schemas import (
    EffectiveVisualReviewState,
    VisualAdjudicationAction,
)
from cumcm_agent.ingestion.visual_adjudication_service import (
    VisualAdjudicationService,
)
from cumcm_agent.ingestion.visual_review_schemas import VisualReviewStatus


def build_parser() -> argparse.ArgumentParser:
    """Build the visual-adjudication command parser."""

    parser = argparse.ArgumentParser(
        description="Review private visual-enhancement artifacts without calling a model."
    )
    parser.add_argument(
        "--private-root",
        type=Path,
        default=Path("data/private"),
        help="Private root containing queue and visual artifacts.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    list_parser = subparsers.add_parser("list", help="List reviewable artifacts.")
    list_parser.add_argument("--status", action="append", default=[])
    list_parser.add_argument("--document-id")
    list_parser.add_argument("--provider")
    list_parser.add_argument("--limit", type=int, default=50)
    list_parser.add_argument("--all", action="store_true")
    list_parser.add_argument("--json", action="store_true")

    show_parser = subparsers.add_parser("show", help="Show one comparison view.")
    show_parser.add_argument("queue_item_id")
    show_parser.add_argument("--excerpt-chars", type=int, default=2000)
    show_parser.add_argument("--json", action="store_true")

    for command in ("approve", "reject", "request-correction", "add-note"):
        action_parser = subparsers.add_parser(command)
        action_parser.add_argument("queue_item_id")
        action_parser.add_argument("--reviewer", required=True)
        action_parser.add_argument("--note", action="append", default=[])
        action_parser.add_argument("--json", action="store_true")

    return parser


def _print_json(value: BaseModel | tuple[BaseModel, ...]) -> None:
    if isinstance(value, BaseModel):
        payload: object = value.model_dump(mode="json")
    else:
        payload = [item.model_dump(mode="json") for item in value]
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def _action_for_command(command: str) -> VisualAdjudicationAction:
    return {
        "approve": VisualAdjudicationAction.APPROVED,
        "reject": VisualAdjudicationAction.REJECTED,
        "request-correction": VisualAdjudicationAction.CORRECTION_REQUESTED,
        "add-note": VisualAdjudicationAction.NOTE_ADDED,
    }[command]


def main(argv: list[str] | None = None) -> int:
    """Run one adjudication command with typed failures."""

    args = build_parser().parse_args(argv)
    service = VisualAdjudicationService(args.private_root)

    try:
        if args.command == "list":
            known_statuses = {status.value for status in VisualReviewStatus} | {
                state.value for state in EffectiveVisualReviewState
            }
            unknown = sorted(set(args.status) - known_statuses)
            if unknown:
                raise ValueError("unknown status filter(s): " + ", ".join(unknown))
            rows = service.list_items(
                statuses=set(args.status) or None,
                document_id=args.document_id,
                provider=args.provider,
                limit=args.limit,
                include_all=args.all,
            )
            if args.json:
                _print_json(rows)
            else:
                print(f"Items: {len(rows)}")
                for row in rows:
                    print(
                        f"{row.queue_item_id} "
                        f"queue={row.queue_status.value} "
                        f"review={row.effective_state.value} "
                        f"provider={row.provider.value} "
                        f"model={row.model} "
                        f"hash={row.artifact_sha256[:12]} "
                        f"warnings={row.warning_count}"
                    )
                    print(f"  artifact: {row.artifact_private_path}")
            return 0

        if args.command == "show":
            detail = service.show(
                args.queue_item_id,
                excerpt_chars=args.excerpt_chars,
            )
            if args.json:
                _print_json(detail)
            else:
                print(f"Queue item: {detail.queue_item_id}")
                print(f"Document:   {detail.document_id}")
                print(f"Page:       {detail.page_number}")
                print(f"Queue:      {detail.queue_status.value}")
                print(f"Review:     {detail.effective_review.state.value}")
                print(f"Provider:   {detail.provider.value}")
                print(f"Model:      {detail.model}")
                print(f"Artifact:   {detail.artifact_private_path}")
                print(f"SHA-256:    {detail.artifact_sha256}")
                print(f"PDF:        {detail.source_private_path} page {detail.page_number}")
                print(f"Image:      {detail.rendered_image_private_path}")
                print(f"Extraction: {detail.extraction_artifact_path}")
                print("")
                print("Extraction excerpt:")
                print(detail.extraction_text_excerpt or "[empty]")
                print("")
                print("Visual transcription:")
                print(detail.transcription_markdown or "[empty]")
                print("")
                print("LaTeX blocks:")
                for value in detail.latex_blocks:
                    print(f"- {value}")
                print("Tables:")
                for value in detail.table_markdown:
                    print(f"- {value}")
                print("Code blocks:")
                for value in detail.code_blocks:
                    print(f"- {value}")
                print(f"Summary:    {detail.visual_summary}")
                print(f"Confidence: {detail.confidence}")
                print(f"Review required: {detail.review_required}")
                print("Warnings:")
                for warning in detail.warnings:
                    print(f"- {warning}")
                print("History:")
                for event in detail.history:
                    notes = " | ".join(event.notes) if event.notes else "[none]"
                    print(
                        f"- {event.reviewed_at.isoformat()} "
                        f"{event.action.value} by {event.reviewer} "
                        f"hash={event.artifact_sha256[:12]} notes={notes}"
                    )
            return 0

        result = service.apply_action(
            args.queue_item_id,
            action=_action_for_command(args.command),
            reviewer=args.reviewer,
            notes=args.note,
        )
        if args.json:
            _print_json(result)
        else:
            print(f"Event:       {result.event.event_id}")
            print("Ledger:      " + ("created" if result.event_created else "already present"))
            print(f"Action:      {result.event.action.value}")
            print(f"Reviewer:    {result.event.reviewer}")
            print(f"Artifact:    {result.event.artifact_private_path}")
            print(f"SHA-256:     {result.event.artifact_sha256}")
            print(f"Queue:       {result.queue_status.value}")
            print(f"Review:      {result.effective_review.state.value}")
        return 0
    except (VisualAdjudicationError, ValidationError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
