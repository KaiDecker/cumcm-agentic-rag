"""Command-line entry point for existing PDF manifest ingestion."""

from __future__ import annotations

import argparse
from pathlib import Path

from cumcm_agent.ingestion.pdf_pipeline import PdfIngestionService
from cumcm_agent.ingestion.pipeline_schemas import PdfIngestionOutcome


def build_parser() -> argparse.ArgumentParser:
    """Build the PDF manifest ingestion argument parser."""

    parser = argparse.ArgumentParser(
        description="Register and extract every PDF in a validated JSONL manifest."
    )
    parser.add_argument("--private-root", type=Path, default=Path("data/private"))
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--run-id")
    parser.add_argument("--overwrite-extraction", action="store_true")
    parser.add_argument("--retry-failed", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run manifest ingestion and return nonzero when any item fails."""

    args = build_parser().parse_args(argv)
    private_root = args.private_root.resolve()
    manifest = args.manifest
    if not manifest.is_absolute():
        manifest = private_root / manifest

    service = PdfIngestionService(private_root)
    report = service.ingest_manifest(
        manifest,
        overwrite_extraction=args.overwrite_extraction,
        retry_failed=args.retry_failed,
        run_id=args.run_id,
    )
    for item in report.items:
        if item.outcome is PdfIngestionOutcome.FAILED:
            print(f"FAILED  {item.document_id}: {item.error_type}: {item.error_message}")
        else:
            print(f"{item.outcome.value.upper():8} {item.document_id}")

    print(f"Run: {report.run_id}")
    print(f"Total: {report.total_count}")
    print(f"Extracted: {report.extracted_count}")
    print(f"Reused: {report.reused_count}")
    print(f"Failed: {report.failed_count}")
    return 1 if report.failed_count else 0


if __name__ == "__main__":
    raise SystemExit(main())
