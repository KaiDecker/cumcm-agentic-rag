"""CLI for PaperCard human review and formal publication."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from cumcm_agent.cards.review_publication_exceptions import PaperCardReviewError
from cumcm_agent.cards.review_publication_schemas import (
    CardDecisionSource,
    CardReviewAction,
)
from cumcm_agent.cards.review_publication_service import (
    PaperCardReviewPublicationService,
)


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser."""

    parser = argparse.ArgumentParser(
        description=(
            "Review private PaperCard drafts and publish only exact, "
            "fingerprint-bound human approvals."
        )
    )
    parser.add_argument("--private-root", type=Path, default=Path("data/private"))
    parser.add_argument("--card-root", type=Path, default=Path("data/cards"))
    subparsers = parser.add_subparsers(dest="command", required=True)

    list_parser = subparsers.add_parser("list", help="List current private drafts")
    list_parser.add_argument(
        "--state",
        choices=["unreviewed", "approved", "rejected", "correction_requested", "stale"],
    )
    list_parser.add_argument("--json", action="store_true")

    show_parser = subparsers.add_parser("show", help="Show one draft and verification report")
    show_parser.add_argument("document_id")
    show_parser.add_argument("--json", action="store_true")

    for command in ("approve", "reject", "request-correction", "add-note"):
        action_parser = subparsers.add_parser(command)
        action_parser.add_argument("document_id")
        action_parser.add_argument("--reviewer", required=True)
        action_parser.add_argument("--note", action="append", default=[])
        action_parser.add_argument(
            "--decision-source",
            choices=[item.value for item in CardDecisionSource],
            default=CardDecisionSource.HUMAN.value,
        )
        action_parser.add_argument("--acknowledge-warning", action="append", default=[])
        action_parser.add_argument("--acknowledge-all-warnings", action="store_true")

    publish_parser = subparsers.add_parser("publish")
    publish_parser.add_argument("document_id")
    publish_parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run one card-review or publication command."""

    args = build_parser().parse_args(argv)
    service = PaperCardReviewPublicationService(
        args.private_root,
        card_root=args.card_root,
    )
    try:
        if args.command == "list":
            summaries = service.list_summaries()
            if args.state is not None:
                summaries = tuple(item for item in summaries if item.state.value == args.state)
            if args.json:
                print(
                    json.dumps(
                        [item.model_dump(mode="json") for item in summaries],
                        ensure_ascii=False,
                        indent=2,
                    )
                )
            else:
                for item in summaries:
                    print(
                        f"{item.state.value:22} {item.document_id} "
                        f"published={'yes' if item.published else 'no'} "
                        f"events={item.event_count} warnings={len(item.warnings)}"
                    )
                print(f"Total: {len(summaries)}")
            return 0

        if args.command == "show":
            context = service.inspect(args.document_id)
            summary = service.summary(args.document_id)
            payload = {
                "summary": summary.model_dump(mode="json"),
                "draft": context.draft.model_dump(mode="json"),
                "verification": context.verification.model_dump(mode="json"),
                "draft_path": str(context.draft_path),
            }
            if args.json:
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            else:
                print(f"Document: {summary.document_id}")
                print(f"Draft: {summary.draft_id}")
                print(f"State: {summary.state.value}")
                print(f"Published: {'yes' if summary.published else 'no'}")
                print(f"Risk score: {context.verification.risk_score}")
                print(f"Publishable: {context.verification.passed}")
                print(f"Title: {context.draft.card.title}")
                print(f"Warnings: {len(context.draft.warnings)}")
                for check in context.verification.checks:
                    print(f"{check.status.value.upper():7} {check.name}: {check.details}")
            return 0

        if args.command == "publish":
            result = service.publish(args.document_id)
            if args.json:
                print(result.model_dump_json(indent=2))
            else:
                print(
                    f"{result.action.value.upper()}: {result.card.card_id} -> {result.public_path}"
                )
                print(f"Publication: {result.record.publication_id}")
            return 0

        action = {
            "approve": CardReviewAction.APPROVED,
            "reject": CardReviewAction.REJECTED,
            "request-correction": CardReviewAction.CORRECTION_REQUESTED,
            "add-note": CardReviewAction.NOTE_ADDED,
        }[args.command]
        event, created = service.apply_action(
            args.document_id,
            action=action,
            reviewer=args.reviewer,
            notes=args.note,
            decision_source=CardDecisionSource(args.decision_source),
            acknowledged_warnings=args.acknowledge_warning,
            acknowledge_all_warnings=args.acknowledge_all_warnings,
        )
        status = "CREATED" if created else "REUSED"
        print(f"{status}: {event.event_id}")
        print(f"Action: {event.action.value}")
        print(f"Draft SHA-256: {event.draft_artifact_sha256}")
        return 0
    except PaperCardReviewError as exc:
        print(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
