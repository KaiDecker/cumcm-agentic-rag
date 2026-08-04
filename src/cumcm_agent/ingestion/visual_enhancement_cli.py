"""Dry-run-first CLI for selected multimodal visual-review enhancement."""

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
from cumcm_agent.llm.routing import (
    LlmCapability,
    LlmProfile,
    LlmRouteSource,
    LlmRoutingSettings,
    ResolvedLlmRoute,
    resolve_llm_route,
)
from cumcm_agent.llm.schemas import LlmImageDetail


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Plan or execute selected PDF-page visual enhancement."
    )
    parser.add_argument(
        "--profile",
        choices=[profile.value for profile in LlmProfile],
        help="Capability-routing profile. Uses .env when omitted.",
    )
    parser.add_argument(
        "--provider",
        choices=["qwen", "openai", "third_party_codex"],
        help="Explicit one-run vision-provider override.",
    )
    parser.add_argument("--private-root", type=Path, default=Path("data/private"))
    parser.add_argument("--document-id", action="append", default=[])
    parser.add_argument("--queue-item-id", action="append", default=[])
    parser.add_argument("--max-pages", type=int, default=5)
    parser.add_argument("--retry-failed", action="store_true")
    parser.add_argument(
        "--retry-correction-requested",
        action="store_true",
        help="Explicitly allow correction-requested items to be selected again.",
    )
    parser.add_argument("--model")
    parser.add_argument("--base-url")
    parser.add_argument("--api-key-env")
    parser.add_argument(
        "--detail",
        choices=[detail.value for detail in LlmImageDetail],
        default=LlmImageDetail.HIGH.value,
    )
    parser.add_argument("--dpi", type=int, default=144)
    parser.add_argument("--max-output-tokens", type=int)
    parser.add_argument(
        "--timeout-seconds",
        type=float,
        help="Override the provider wait time for this run (greater than 0, at most 600).",
    )
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--execute", action="store_true")
    return parser


def _explicit_route(args: argparse.Namespace) -> ResolvedLlmRoute:
    if args.provider is None:
        raise AssertionError("explicit route requires --provider")
    if args.provider == "qwen":
        defaults = LlmSettings.qwen_defaults()
    elif args.provider == "openai":
        defaults = LlmSettings.openai_defaults()
    else:
        defaults = LlmSettings.third_party_codex_defaults()

    values = defaults.model_dump(mode="python")
    if args.model is not None:
        values["model"] = args.model
    if args.base_url is not None:
        values["base_url"] = args.base_url
    if args.api_key_env is not None:
        values["api_key_env"] = args.api_key_env
    if args.max_output_tokens is not None:
        values["default_max_output_tokens"] = args.max_output_tokens
    if args.timeout_seconds is not None:
        values["timeout_seconds"] = args.timeout_seconds

    return ResolvedLlmRoute(
        profile=LlmProfile.DISABLED,
        capability=LlmCapability.VISION,
        source=LlmRouteSource.EXPLICIT,
        settings=LlmSettings.model_validate(values),
    )


def _routed_route(args: argparse.Namespace) -> ResolvedLlmRoute:
    routing = LlmRoutingSettings()
    if args.profile is not None:
        routing = LlmRoutingSettings.model_validate(
            {
                **routing.model_dump(mode="python"),
                "profile": args.profile,
            }
        )
    route = resolve_llm_route(
        LlmCapability.VISION,
        routing,
        model=args.model,
        base_url=args.base_url,
        api_key_env=args.api_key_env,
        max_output_tokens=args.max_output_tokens,
    )
    if args.timeout_seconds is None:
        return route

    values = route.settings.model_dump(mode="python")
    values["timeout_seconds"] = args.timeout_seconds
    return ResolvedLlmRoute(
        profile=route.profile,
        capability=route.capability,
        source=route.source,
        settings=LlmSettings.model_validate(values),
    )


def _route(args: argparse.Namespace) -> ResolvedLlmRoute:
    if args.provider is not None and args.profile is not None:
        raise SystemExit("--provider and --profile cannot be used together")
    if args.provider is not None:
        return _explicit_route(args)
    return _routed_route(args)


def main() -> int:
    args = build_parser().parse_args()
    if not 1 <= args.max_pages <= MAX_SELECTED_PAGES:
        raise SystemExit(f"--max-pages must be between 1 and {MAX_SELECTED_PAGES}")
    if args.timeout_seconds is not None and not 0 < args.timeout_seconds <= 600:
        raise SystemExit("--timeout-seconds must be greater than 0 and at most 600")

    route = _route(args)
    settings = route.settings
    max_output_tokens = settings.default_max_output_tokens
    queue_store = JsonVisualReviewQueueStore(args.private_root)
    selected = select_visual_review_items(
        queue_store.load(),
        document_ids=set(args.document_id) or None,
        queue_item_ids=set(args.queue_item_id) or None,
        max_pages=args.max_pages,
        retry_failed=args.retry_failed,
        retry_correction_requested=args.retry_correction_requested,
    )

    print(f"Routing profile: {route.profile_label}")
    print(f"Route source: {route.source.value}")
    print(f"Capability: {route.capability.value}")
    print(f"Provider: {settings.provider}")
    print(f"Model: {settings.model}")
    print(f"Endpoint: {route.endpoint}")
    print(f"Timeout seconds: {settings.timeout_seconds:g}")
    print(f"Maximum output tokens: {max_output_tokens}")
    print(f"Image detail hint: {args.detail}")
    print(f"DPI: {args.dpi}")
    print(f"Maximum selected pages: {args.max_pages}")
    print(f"Selected pages: {len(selected)}")
    for item in selected:
        issues = ",".join(issue.value for issue in item.issue_types)
        print(f"  {item.queue_item_id} [{issues}]")

    if not args.execute:
        print("Dry run only. Re-run with --execute to render pages and send requests.")
        return 0
    if not selected:
        print("No eligible queue items selected.")
        return 0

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
        retry_correction_requested=args.retry_correction_requested,
        model=settings.model,
        detail=LlmImageDetail(args.detail),
        dpi=args.dpi,
        max_output_tokens=max_output_tokens,
        overwrite=args.overwrite,
    )
    print(f"Processed: {summary.processed_count}")
    print(f"Reused: {summary.reused_count}")
    print(f"Completed: {summary.completed_count}")
    print(f"Needs review: {summary.needs_review_count}")
    print(f"Failed: {summary.failed_count}")
    for failure in summary.failure_messages:
        print(f"  Failure: {failure}")
    print(f"Input tokens: {summary.input_tokens}")
    print(f"Output tokens: {summary.output_tokens}")
    print(f"Artifacts: {(args.private_root / 'visual_enhancements' / 'pdf').resolve()}")
    return 1 if summary.failed_count else 0


if __name__ == "__main__":
    raise SystemExit(main())
