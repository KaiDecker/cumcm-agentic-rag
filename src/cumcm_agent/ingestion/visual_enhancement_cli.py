"""Dry-run-first CLI for selected OpenAI visual-review queue enhancement."""

from __future__ import annotations

import argparse
from pathlib import Path

from cumcm_agent.ingestion.pdf_page_renderer import PdfPageRenderer
from cumcm_agent.ingestion.visual_enhancement_service import (
    MAX_SELECTED_PAGES,
    VisualEnhancementService,
    select_visual_review_items,
)
from cumcm_agent.ingestion.visual_review_store import JsonVisualReviewQueueStore
from cumcm_agent.llm.config import LlmSettings
from cumcm_agent.llm.factory import build_llm_provider
from cumcm_agent.llm.schemas import LlmImageDetail


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Plan or execute selected OpenAI PDF-page visual enhancement."
    )
    parser.add_argument("--private-root", type=Path, default=Path("data/private"))
    parser.add_argument("--document-id", action="append", default=[])
    parser.add_argument("--queue-item-id", action="append", default=[])
    parser.add_argument("--max-pages", type=int, default=5)
    parser.add_argument("--retry-failed", action="store_true")
    parser.add_argument("--model", default="gpt-5.6-luna")
    parser.add_argument("--base-url", default="https://api.openai.com/v1")
    parser.add_argument("--api-key-env", default="OPENAI_API_KEY")
    parser.add_argument(
        "--detail",
        choices=[detail.value for detail in LlmImageDetail],
        default=LlmImageDetail.HIGH.value,
    )
    parser.add_argument("--dpi", type=int, default=144)
    parser.add_argument("--max-output-tokens", type=int, default=2048)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--execute", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if not 1 <= args.max_pages <= MAX_SELECTED_PAGES:
        raise SystemExit(f"--max-pages must be between 1 and {MAX_SELECTED_PAGES}")
    queue_store = JsonVisualReviewQueueStore(args.private_root)
    selected = select_visual_review_items(
        queue_store.load(),
        document_ids=set(args.document_id) or None,
        queue_item_ids=set(args.queue_item_id) or None,
        max_pages=args.max_pages,
        retry_failed=args.retry_failed,
    )
    print("Provider: openai")
    print(f"Model: {args.model}")
    print(f"Endpoint: {args.base_url.rstrip('/')}/responses")
    print(f"Image detail: {args.detail}")
    print(f"DPI: {args.dpi}")
    print(f"Maximum selected pages: {args.max_pages}")
    print(f"Selected pages: {len(selected)}")
    for item in selected:
        issues = ",".join(issue.value for issue in item.issue_types)
        print(f"  {item.queue_item_id} [{issues}]")

    if not args.execute:
        print("Dry run only. Re-run with --execute to render pages and send billable requests.")
        return 0
    if not selected:
        print("No eligible queue items selected.")
        return 0

    settings = LlmSettings.openai_defaults(
        model=args.model,
        base_url=args.base_url,
        api_key_env=args.api_key_env,
        default_max_output_tokens=args.max_output_tokens,
    )
    provider = build_llm_provider(settings)
    service = VisualEnhancementService(
        args.private_root,
        provider=provider,
        renderer=PdfPageRenderer(args.private_root),
        queue_store=queue_store,
    )
    summary = service.run(
        document_ids=set(args.document_id) or None,
        queue_item_ids=set(args.queue_item_id) or None,
        max_pages=args.max_pages,
        retry_failed=args.retry_failed,
        model=args.model,
        detail=LlmImageDetail(args.detail),
        dpi=args.dpi,
        max_output_tokens=args.max_output_tokens,
        overwrite=args.overwrite,
    )
    print(f"Processed: {summary.processed_count}")
    print(f"Reused: {summary.reused_count}")
    print(f"Completed: {summary.completed_count}")
    print(f"Needs review: {summary.needs_review_count}")
    print(f"Failed: {summary.failed_count}")
    print(f"Input tokens: {summary.input_tokens}")
    print(f"Output tokens: {summary.output_tokens}")
    print(f"Artifacts: {(args.private_root / 'visual_enhancements' / 'pdf').resolve()}")
    return 1 if summary.failed_count else 0


if __name__ == "__main__":
    raise SystemExit(main())
