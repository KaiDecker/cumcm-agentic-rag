"""Command-line entry point for the evidence-grounded Agentic RAG query flow."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from typing import Any

from cumcm_agent.agent.exceptions import AgenticRagError
from cumcm_agent.agent.schemas import AgentQueryRequest
from cumcm_agent.agent.service import AgenticRagQueryService
from cumcm_agent.cards.enums import EvidenceLevel, PaperKind
from cumcm_agent.cards.lexical_retrieval_service import PaperCardLexicalRetrievalService
from cumcm_agent.llm.exceptions import LlmError
from cumcm_agent.llm.factory import build_llm_provider
from cumcm_agent.llm.routing import (
    LlmCapability,
    LlmProfile,
    LlmRoutingSettings,
    resolve_llm_route,
)


def build_parser() -> argparse.ArgumentParser:
    """Build the stable PR24 command-line interface."""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-root", default="data/private")
    parser.add_argument("--card-root", default="data/cards")
    parser.add_argument("--profile", choices=[item.value for item in LlmProfile])
    parser.add_argument("--model")
    parser.add_argument("--max-output-tokens", type=int, default=4096)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--question", required=True)
    parser.add_argument("--response-language", default="zh-CN")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--max-search-queries", type=int, default=3)
    parser.add_argument("--max-evidence-items", type=int, default=30)
    parser.add_argument("--year-from", type=int)
    parser.add_argument("--year-to", type=int)
    parser.add_argument("--simulation-year", type=int)
    parser.add_argument("--contest")
    parser.add_argument("--problem-code")
    parser.add_argument(
        "--paper-kind",
        action="append",
        default=[],
        choices=[item.value for item in PaperKind],
    )
    parser.add_argument(
        "--evidence-level",
        action="append",
        default=[],
        choices=[item.value for item in EvidenceLevel],
    )
    parser.add_argument("--method", action="append", default=[])
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run a dry-run route check or one explicit model-backed query."""

    args = build_parser().parse_args(argv)
    try:
        routing = LlmRoutingSettings()
        if args.profile is not None:
            routing = LlmRoutingSettings(profile=LlmProfile(args.profile))
        route = resolve_llm_route(
            LlmCapability.TEXT,
            routing,
            model=args.model,
            max_output_tokens=args.max_output_tokens,
        )
        retrieval = PaperCardLexicalRetrievalService(
            args.private_root,
            card_root=args.card_root,
        )
        status = retrieval.status()
        if not args.execute:
            payload: dict[str, Any] = {
                "mode": "dry_run",
                "question_sent": False,
                "profile": route.profile.value,
                "route_source": route.source.value,
                "provider": route.settings.provider,
                "model": route.settings.model,
                "endpoint": route.endpoint,
                "index_state": status.state.value,
                "index_path": status.index_path,
                "current_document_count": status.current_document_count,
            }
            _print_payload(payload, as_json=args.json)
            return 0

        provider = build_llm_provider(route.settings)
        service = AgenticRagQueryService(
            args.private_root,
            provider=provider,
            card_root=args.card_root,
            model=args.model or route.settings.model,
            synthesis_max_output_tokens=args.max_output_tokens,
        )
        result = service.query(
            AgentQueryRequest(
                question=args.question,
                response_language=args.response_language,
                limit_per_query=args.limit,
                max_search_queries=args.max_search_queries,
                max_evidence_items=args.max_evidence_items,
                publication_year_from=args.year_from,
                publication_year_to=args.year_to,
                simulation_year=args.simulation_year,
                contest_name=args.contest,
                problem_code=args.problem_code,
                paper_kinds=tuple(PaperKind(value) for value in args.paper_kind),
                evidence_levels=tuple(EvidenceLevel(value) for value in args.evidence_level),
                methods=tuple(args.method),
            )
        )
        if args.json:
            print(result.model_dump_json(indent=2))
        else:
            _print_human_result(result.model_dump(mode="json"))
        return 0
    except (AgenticRagError, LlmError, ValueError) as exc:
        print(f"ERROR: {exc}")
        return 1


def _print_payload(payload: dict[str, Any], *, as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
        return
    for key, value in payload.items():
        print(f"{key}: {value}")


def _print_human_result(payload: dict[str, Any]) -> None:
    report = payload["final_report"]
    print(f"Status: {report['status']}")
    if report.get("answer_summary"):
        print(f"Summary: {report['answer_summary']}")
    for claim in report.get("claims", []):
        print(f"- {claim['claim']} [{', '.join(claim['citation_ids'])}]")
    for method in report.get("candidate_methods", []):
        print(f"Method: {method['method_name']}")
        print(f"  rationale: {method['rationale']}")
        print(f"  suitability: {method['suitability']}")
        print(f"  citations: {', '.join(method['citation_ids'])}")
    if report.get("refusal_reason"):
        print(f"Reason: {report['refusal_reason']}")
    verification = payload["citation_verification"]
    print(f"Citation verification: {'passed' if verification['valid'] else 'failed'}")
    print(f"Evidence items: {len(payload['evidence_catalog'])}")


if __name__ == "__main__":
    raise SystemExit(main())
