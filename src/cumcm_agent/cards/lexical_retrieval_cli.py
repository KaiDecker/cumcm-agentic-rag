"""CLI for deterministic PaperCard lexical indexing and search."""

from __future__ import annotations

import argparse
from pathlib import Path

from cumcm_agent.cards.enums import EvidenceLevel, PaperKind
from cumcm_agent.cards.lexical_retrieval_exceptions import PaperCardLexicalRetrievalError
from cumcm_agent.cards.lexical_retrieval_schemas import (
    MethodEvidenceBacklink,
    PaperCardLexicalSearchRequest,
)
from cumcm_agent.cards.lexical_retrieval_service import PaperCardLexicalRetrievalService


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser."""

    parser = argparse.ArgumentParser(
        description=(
            "Build and query a deterministic lexical index over published or trusted "
            "PaperCards only."
        )
    )
    parser.add_argument("--private-root", type=Path, default=Path("data/private"))
    parser.add_argument("--card-root", type=Path, default=Path("data/cards"))
    subparsers = parser.add_subparsers(dest="command", required=True)

    build_command = subparsers.add_parser("build", help="Build or reuse the lexical index")
    build_command.add_argument("--json", action="store_true")

    status_command = subparsers.add_parser("status", help="Show lexical-index freshness")
    status_command.add_argument("--json", action="store_true")

    search_command = subparsers.add_parser("search", help="Search formal PaperCards")
    search_command.add_argument("--query", required=True)
    search_command.add_argument("--limit", type=int, default=10)
    search_command.add_argument("--year-from", type=int)
    search_command.add_argument("--year-to", type=int)
    search_command.add_argument("--simulation-year", type=int)
    search_command.add_argument("--contest")
    search_command.add_argument("--problem-code")
    search_command.add_argument(
        "--paper-kind",
        action="append",
        choices=[item.value for item in PaperKind],
        default=[],
    )
    search_command.add_argument(
        "--evidence-level",
        action="append",
        choices=[item.value for item in EvidenceLevel],
        default=[],
    )
    search_command.add_argument("--method", action="append", default=[])
    search_command.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run one lexical-index or search command."""

    args = build_parser().parse_args(argv)
    service = PaperCardLexicalRetrievalService(
        args.private_root,
        card_root=args.card_root,
    )
    try:
        if args.command == "build":
            build_result = service.build()
            if args.json:
                print(build_result.model_dump_json(indent=2))
            else:
                print(
                    f"{build_result.action.value.upper()}: {build_result.index.index_id} "
                    f"documents={build_result.index.document_count}"
                )
                print(f"Path: {build_result.index_path}")
            return 0

        if args.command == "status":
            status = service.status()
            if args.json:
                print(status.model_dump_json(indent=2))
            else:
                print(f"State: {status.state.value}")
                print(f"Path: {status.index_path}")
                stored_count = (
                    status.stored_document_count
                    if status.stored_document_count is not None
                    else "-"
                )
                print(f"Documents: stored={stored_count} current={status.current_document_count}")
                print(
                    "Corpus SHA-256: "
                    f"stored={status.stored_corpus_sha256 or '-'} "
                    f"current={status.current_corpus_sha256}"
                )
            return 0

        request = PaperCardLexicalSearchRequest(
            query=args.query,
            limit=args.limit,
            publication_year_from=args.year_from,
            publication_year_to=args.year_to,
            simulation_year=args.simulation_year,
            contest_name=args.contest,
            problem_code=args.problem_code,
            paper_kinds=tuple(PaperKind(value) for value in args.paper_kind),
            evidence_levels=tuple(EvidenceLevel(value) for value in args.evidence_level),
            methods=tuple(args.method),
        )
        search_result = service.search(request)
        if args.json:
            print(search_result.model_dump_json(indent=2))
            return 0

        print(f"Index: {search_result.index_id}")
        print(f"Query tokens: {' '.join(search_result.query_tokens)}")
        print(f"Candidates: {search_result.total_candidates}")
        for hit in search_result.hits:
            print(f"{hit.rank}. {hit.score:.8f} {hit.card_id} ({hit.publication_year}) {hit.title}")
            fields = ", ".join(f"{item.field}={item.score:.8f}" for item in hit.field_contributions)
            print(f"   fields: {fields}")
            for backlink in hit.evidence_backlinks:
                location = _format_backlink_location(backlink)
                print(f"   evidence: {backlink.method_name} -> {location}")
        print(f"Total hits: {len(search_result.hits)}")
        return 0
    except PaperCardLexicalRetrievalError as exc:
        print(f"ERROR: {exc}")
        return 1


def _format_backlink_location(backlink: MethodEvidenceBacklink) -> str:
    source_id = backlink.source_id or "unknown-source"
    page_start = backlink.page_start
    page_end = backlink.page_end
    section = backlink.section
    source_anchor = backlink.source_anchor
    parts = [source_id]
    if page_start is not None:
        page_text = str(page_start)
        if page_end is not None and page_end != page_start:
            page_text += f"-{page_end}"
        parts.append(f"pages={page_text}")
    if section is not None:
        parts.append(f"section={section}")
    if source_anchor is not None:
        parts.append(f"anchor={source_anchor}")
    return " ".join(parts)


if __name__ == "__main__":
    raise SystemExit(main())
