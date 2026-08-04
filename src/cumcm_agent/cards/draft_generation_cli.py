"""Dry-run-first CLI for segmentation-aware private PaperCard drafts."""

from __future__ import annotations

import argparse
from pathlib import Path

from cumcm_agent.cards.draft_generation_service import (
    PaperCardDraftGenerationService,
    PaperCardDraftPlanAction,
    PaperCardDraftWriteAction,
    audit_promoted_page_citations,
)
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
from cumcm_agent.llm.schemas import LlmProviderName

MAX_SELECTED_DOCUMENTS = 10


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser."""

    parser = argparse.ArgumentParser(
        description=(
            "Plan or generate private PaperCard drafts from current segmentation "
            "artifacts. Drafts require later human review and are not published."
        )
    )
    parser.add_argument(
        "--profile",
        choices=[profile.value for profile in LlmProfile],
        help="Capability-routing profile. Uses .env when omitted.",
    )
    parser.add_argument(
        "--provider",
        choices=["deepseek", "openai", "qwen", "third_party_codex"],
        help="Explicit one-run text-provider override.",
    )
    parser.add_argument("--private-root", type=Path, default=Path("data/private"))
    parser.add_argument(
        "--document-id",
        action="append",
        default=[],
        help="Document ID to process. Repeat to select multiple documents.",
    )
    parser.add_argument("--max-documents", type=int, default=2)
    parser.add_argument("--max-input-characters", type=int, default=120_000)
    parser.add_argument("--max-output-tokens", type=int, default=8_192)
    parser.add_argument("--timeout-seconds", type=float)
    parser.add_argument("--model")
    parser.add_argument("--base-url")
    parser.add_argument("--api-key-env")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--execute", action="store_true")
    return parser


def _explicit_route(args: argparse.Namespace) -> ResolvedLlmRoute:
    if args.provider is None:
        raise AssertionError("explicit route requires --provider")
    if args.provider == "deepseek":
        defaults = LlmSettings.deepseek_defaults()
    elif args.provider == "openai":
        defaults = LlmSettings.openai_defaults()
    elif args.provider == "qwen":
        defaults = LlmSettings.qwen_defaults()
    else:
        defaults = LlmSettings.third_party_codex_defaults()

    values = defaults.model_dump(mode="python")
    if args.model is not None:
        values["model"] = args.model
    if args.base_url is not None:
        values["base_url"] = args.base_url
    if args.api_key_env is not None:
        values["api_key_env"] = args.api_key_env
    values["default_max_output_tokens"] = args.max_output_tokens
    if args.timeout_seconds is not None:
        values["timeout_seconds"] = args.timeout_seconds
    return ResolvedLlmRoute(
        profile=LlmProfile.DISABLED,
        capability=LlmCapability.TEXT,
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
        LlmCapability.TEXT,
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


def main(argv: list[str] | None = None) -> int:
    """Plan or execute private draft generation."""

    args = build_parser().parse_args(argv)
    if not 1 <= args.max_documents <= MAX_SELECTED_DOCUMENTS:
        raise SystemExit(f"--max-documents must be between 1 and {MAX_SELECTED_DOCUMENTS}")
    if not 5_000 <= args.max_input_characters <= 500_000:
        raise SystemExit("--max-input-characters must be between 5000 and 500000")
    if not 1 <= args.max_output_tokens <= 131_072:
        raise SystemExit("--max-output-tokens must be between 1 and 131072")
    if args.timeout_seconds is not None and not 0 < args.timeout_seconds <= 600:
        raise SystemExit("--timeout-seconds must be greater than 0 and at most 600")

    route = _route(args)
    settings = route.settings
    service = PaperCardDraftGenerationService(args.private_root)
    if args.document_id:
        selected_ids = sorted(set(args.document_id))
        if len(selected_ids) > args.max_documents:
            raise SystemExit(
                "explicit document selection exceeds --max-documents; raise the limit deliberately"
            )
    else:
        selected_ids = [result.document_id for result in service.segmentation_store.list_results()][
            : args.max_documents
        ]
    if not selected_ids:
        raise SystemExit("no segmentation artifacts were selected")

    print(f"Routing profile: {route.profile_label}")
    print(f"Route source: {route.source.value}")
    print(f"Capability: {route.capability.value}")
    print(f"Provider: {settings.provider}")
    print(f"Model: {settings.model}")
    print(f"Endpoint: {route.endpoint}")
    print(f"Timeout seconds: {settings.timeout_seconds:g}")
    print(f"Maximum input characters: {args.max_input_characters}")
    print(f"Maximum output tokens: {settings.default_max_output_tokens}")
    print(f"Selected documents: {len(selected_ids)}")

    prepared_items = []
    failed = 0
    try:
        provider_name = LlmProviderName(settings.provider)
    except ValueError as exc:
        raise SystemExit("text generation is disabled; select a text profile or provider") from exc
    for document_id in selected_ids:
        try:
            prepared = service.prepare(
                document_id,
                provider=provider_name,
                model=settings.model,
                max_input_characters=args.max_input_characters,
                max_output_tokens=settings.default_max_output_tokens,
            )
            prepared_items.append(prepared)
            print(
                f"PLAN    {document_id}: action={prepared.action.value}, "
                f"chunks={len(prepared.included_chunks)}, "
                f"evidence_chars={prepared.included_evidence_characters}, "
                f"omitted={prepared.omitted_chunk_count}, "
                f"promoted_pages={prepared.manifest.promoted_page_count}"
            )
            for warning in prepared.warnings:
                print(f"WARNING {document_id}: {warning}")
        except Exception as exc:
            failed += 1
            print(f"FAILED  {document_id}: {type(exc).__name__}: {exc}")

    if not args.execute:
        print("Mode: dry-run")
        print("No model call or draft write was performed.")
        print(f"Planned: {len(prepared_items)}")
        print(f"Failed: {failed}")
        return 1 if failed else 0

    runnable = [
        item for item in prepared_items if item.action is not PaperCardDraftPlanAction.REUSE
    ]
    provider = build_llm_provider(settings) if runnable else None
    created = 0
    replaced = 0
    reused = 0
    input_tokens = 0
    output_tokens = 0

    for prepared in prepared_items:
        try:
            result = service.generate(
                prepared,
                provider=provider,
                overwrite=args.overwrite,
            )
            input_tokens += result.artifact.usage.input_tokens
            output_tokens += result.artifact.usage.output_tokens
            if result.action is PaperCardDraftWriteAction.CREATED:
                created += 1
            elif result.action is PaperCardDraftWriteAction.REPLACED:
                replaced += 1
            else:
                reused += 1
            print(
                f"{result.action.value.upper():8} {prepared.document.document_id} -> {result.path}"
            )
            promotion_audit = audit_promoted_page_citations(
                result.artifact.card,
                prepared.manifest,
            )
            promoted = (
                ",".join(str(page_number) for page_number in promotion_audit.promoted_page_numbers)
                or "-"
            )
            cited = (
                ",".join(
                    str(page_number) for page_number in promotion_audit.cited_promoted_page_numbers
                )
                or "-"
            )
            uncited = (
                ",".join(
                    str(page_number)
                    for page_number in promotion_audit.uncited_promoted_page_numbers
                )
                or "-"
            )
            print(
                f"AUDIT   {prepared.document.document_id}: "
                f"promoted_pages={promoted}, cited_promoted_pages={cited}, "
                f"uncited_promoted_pages={uncited}"
            )
            if promotion_audit.uncited_promoted_page_numbers:
                print(
                    f"WARNING {prepared.document.document_id}: promoted page text "
                    "entered generation input but was not selected as method evidence"
                )
        except Exception as exc:
            failed += 1
            print(f"FAILED  {prepared.document.document_id}: {type(exc).__name__}: {exc}")

    print("Mode: execute")
    print(f"Created: {created}")
    print(f"Replaced: {replaced}")
    print(f"Reused: {reused}")
    print(f"Failed: {failed}")
    print(f"Input tokens: {input_tokens}")
    print(f"Output tokens: {output_tokens}")
    print(f"Draft root: {(args.private_root / 'card_drafts' / 'papers').resolve()}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
