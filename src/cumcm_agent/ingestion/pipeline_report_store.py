"""Atomic private storage for PDF ingestion batch reports."""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

from pydantic import ValidationError

from cumcm_agent.ingestion.pipeline_schemas import PdfIngestionBatchReport

RUN_ID_RE = re.compile(r"^pdf_run_[a-z0-9][a-z0-9_-]*$")


class PdfIngestionReportNotFoundError(KeyError):
    """Raised when a requested batch report does not exist."""


class PdfIngestionReportCorruptedError(ValueError):
    """Raised when a stored batch report is not valid JSON or schema data."""


class JsonPdfIngestionReportStore:
    """Persist batch reports under the configured private root."""

    def __init__(
        self,
        private_root: Path,
        *,
        report_root: Path | None = None,
    ) -> None:
        self.private_root = private_root.resolve()
        self.report_root = (
            report_root.resolve()
            if report_root is not None
            else self.private_root / "ingestion_reports" / "pdf"
        )
        if not self.report_root.is_relative_to(self.private_root):
            raise ValueError("report_root must be located under private_root")

    def save(
        self,
        report: PdfIngestionBatchReport,
        *,
        overwrite: bool = False,
    ) -> Path:
        """Atomically save one batch report."""

        target = self._report_path(report.run_id)
        if target.exists() and not overwrite:
            raise FileExistsError(f"PDF ingestion report already exists: {report.run_id}")

        target.parent.mkdir(parents=True, exist_ok=True)
        payload = report.model_dump_json(indent=2) + "\n"
        temp_path: Path | None = None

        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="\n",
                dir=target.parent,
                prefix=f".{target.name}.",
                suffix=".tmp",
                delete=False,
            ) as temp_file:
                temp_file.write(payload)
                temp_file.flush()
                os.fsync(temp_file.fileno())
                temp_path = Path(temp_file.name)

            os.replace(temp_path, target)
        finally:
            if temp_path is not None and temp_path.exists():
                temp_path.unlink()

        return target

    def get(self, run_id: str) -> PdfIngestionBatchReport:
        """Load and validate one batch report."""

        path = self._report_path(run_id)
        if not path.is_file():
            raise PdfIngestionReportNotFoundError(run_id)

        try:
            return PdfIngestionBatchReport.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError, ValidationError) as exc:
            raise PdfIngestionReportCorruptedError(f"invalid PDF ingestion report: {path}") from exc

    def list_reports(self) -> tuple[PdfIngestionBatchReport, ...]:
        """Return reports ordered by run ID."""

        if not self.report_root.exists():
            return ()
        return tuple(
            self.get(path.stem) for path in sorted(self.report_root.glob("pdf_run_*.json"))
        )

    def _report_path(self, run_id: str) -> Path:
        """Return a safe report path for a validated run ID."""

        if RUN_ID_RE.fullmatch(run_id) is None:
            raise ValueError(f"invalid run_id: {run_id}")
        return self.report_root / f"{run_id}.json"
