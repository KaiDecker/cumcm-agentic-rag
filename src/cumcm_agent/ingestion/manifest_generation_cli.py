"""Command-line entry point for private PDF manifest generation."""

from __future__ import annotations

import argparse
from pathlib import Path

from cumcm_agent.ingestion.manifest_generation import PdfManifestGenerator
from cumcm_agent.ingestion.manifest_generation_exceptions import PdfManifestGenerationError


def build_parser() -> argparse.ArgumentParser:
    """Build the PDF manifest generation argument parser."""

    parser = argparse.ArgumentParser(
        description="Generate a validated JSONL manifest from convention-based PDF uploads."
    )
    parser.add_argument("--private-root", type=Path, default=Path("data/private"))
    parser.add_argument("--start-year", type=int, required=True)
    parser.add_argument("--end-year", type=int, required=True)
    parser.add_argument("--contest-name", default="CUMCM")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--overwrite", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Generate the manifest and print a bounded validation summary."""

    args = build_parser().parse_args(argv)
    private_root = args.private_root.resolve()
    output = args.output or Path(f"manifests/pdf-corpus-{args.start_year}-{args.end_year}.jsonl")
    generator = PdfManifestGenerator(private_root)
    inspection = generator.inspect(
        start_year=args.start_year,
        end_year=args.end_year,
        contest_name=args.contest_name,
    )

    print(f"Scanned PDFs: {inspection.scanned_pdf_count}")
    print(f"Selected PDFs: {inspection.selected_pdf_count}")
    print(f"Skipped outside range: {inspection.skipped_out_of_range_count}")
    print(f"Valid candidates: {len(inspection.candidates)}")
    print(f"Validation issues: {len(inspection.issues)}")
    for issue in inspection.issues:
        related = f"; related={','.join(issue.related_paths)}" if issue.related_paths else ""
        print(f"ERROR {issue.code.value}: {issue.relative_path}: {issue.message}{related}")

    if not inspection.is_valid:
        return 2

    try:
        generator.write(
            inspection,
            output_path=output,
            overwrite=args.overwrite,
        )
    except (PdfManifestGenerationError, ValueError) as exc:
        print(f"Manifest generation failed: {exc}")
        return 1

    resolved_output = output if output.is_absolute() else private_root / output
    print(f"Manifest: {resolved_output.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
