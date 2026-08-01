"""Command-line entry point for private PDF corpus audits."""

from __future__ import annotations

import argparse
from pathlib import Path

from cumcm_agent.ingestion.corpus_audit import PdfCorpusAuditService
from cumcm_agent.ingestion.corpus_audit_store import JsonPdfCorpusAuditStore


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser."""

    parser = argparse.ArgumentParser(
        description="Audit registered and uploaded private PDF corpus files.",
    )
    parser.add_argument(
        "--private-root",
        type=Path,
        default=Path("data/private"),
        help="Private data root containing uploads, registry, and extraction artifacts.",
    )
    parser.add_argument("--run-id", help="Optional stable ID beginning with pdf_audit_.")
    parser.add_argument("--start-year", type=int, default=2016)
    parser.add_argument("--end-year", type=int, default=2024)
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow replacing an existing report with the same run ID.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run one audit, save JSON and CSV, and print a concise summary."""

    args = build_parser().parse_args(argv)
    service = PdfCorpusAuditService(args.private_root)
    report = service.audit(
        target_year_start=args.start_year,
        target_year_end=args.end_year,
        run_id=args.run_id,
    )
    json_path, csv_path = JsonPdfCorpusAuditStore(args.private_root).save(
        report,
        overwrite=args.overwrite,
    )

    summary = report.summary
    print(f"Audit run: {report.run_id}")
    print(f"Uploaded PDFs: {summary.uploaded_pdf_count}")
    print(f"Registered PDFs: {summary.registered_pdf_count}")
    print(f"Unregistered PDFs: {summary.unregistered_pdf_count}")
    print(
        "Readiness: "
        f"{summary.ready_count} ready, "
        f"{summary.review_count} review, "
        f"{summary.blocked_count} blocked"
    )
    print(f"JSON: {json_path}")
    print(f"CSV:  {csv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
