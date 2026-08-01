"""Atomic private JSON and CSV storage for PDF corpus audits."""

from __future__ import annotations

import csv
import json
import os
import re
import tempfile
from pathlib import Path

from pydantic import ValidationError

from cumcm_agent.ingestion.corpus_audit_schemas import PdfCorpusAuditReport

RUN_ID_RE = re.compile(r"^pdf_audit_[a-z0-9][a-z0-9_-]*$")


class PdfCorpusAuditNotFoundError(KeyError):
    """Raised when a requested corpus audit does not exist."""


class PdfCorpusAuditCorruptedError(ValueError):
    """Raised when a stored audit is not valid JSON or schema data."""


class JsonPdfCorpusAuditStore:
    """Persist private PDF corpus audits as validated JSON plus review CSV."""

    def __init__(
        self,
        private_root: Path,
        *,
        audit_root: Path | None = None,
    ) -> None:
        self.private_root = private_root.resolve()
        self.audit_root = (
            audit_root.resolve()
            if audit_root is not None
            else self.private_root / "corpus_audits" / "pdf"
        )
        if not self.audit_root.is_relative_to(self.private_root):
            raise ValueError("audit_root must be located under private_root")

    def save(
        self,
        report: PdfCorpusAuditReport,
        *,
        overwrite: bool = False,
    ) -> tuple[Path, Path]:
        """Atomically save JSON and CSV representations of one audit."""

        json_path = self._json_path(report.run_id)
        csv_path = self._csv_path(report.run_id)
        if not overwrite and (json_path.exists() or csv_path.exists()):
            raise FileExistsError(f"PDF corpus audit already exists: {report.run_id}")

        self.audit_root.mkdir(parents=True, exist_ok=True)
        self._atomic_write_text(json_path, report.model_dump_json(indent=2) + "\n")
        self._atomic_write_csv(csv_path, report)
        return json_path, csv_path

    def get(self, run_id: str) -> PdfCorpusAuditReport:
        """Load and validate one stored JSON audit."""

        path = self._json_path(run_id)
        if not path.is_file():
            raise PdfCorpusAuditNotFoundError(run_id)

        try:
            return PdfCorpusAuditReport.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError, ValidationError) as exc:
            raise PdfCorpusAuditCorruptedError(f"invalid PDF corpus audit: {path}") from exc

    def list_reports(self) -> tuple[PdfCorpusAuditReport, ...]:
        """Return all stored reports ordered by run ID."""

        if not self.audit_root.exists():
            return ()
        return tuple(
            self.get(path.stem) for path in sorted(self.audit_root.glob("pdf_audit_*.json"))
        )

    @staticmethod
    def _atomic_write_text(target: Path, payload: str) -> None:
        """Write UTF-8 text atomically in the target directory."""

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

    def _atomic_write_csv(self, target: Path, report: PdfCorpusAuditReport) -> None:
        """Write a spreadsheet-friendly item review table atomically."""

        fieldnames = [
            "record_kind",
            "document_id",
            "publication_year",
            "problem_code",
            "paper_code",
            "private_path",
            "readiness",
            "evidence_level",
            "page_count",
            "total_characters",
            "readable_page_ratio",
            "issue_codes",
            "duplicate_private_paths",
            "registered_file_sha256",
            "current_file_sha256",
        ]
        temp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8-sig",
                newline="",
                dir=target.parent,
                prefix=f".{target.name}.",
                suffix=".tmp",
                delete=False,
            ) as temp_file:
                writer = csv.DictWriter(temp_file, fieldnames=fieldnames)
                writer.writeheader()
                for item in report.items:
                    writer.writerow(
                        {
                            "record_kind": "registered",
                            "document_id": item.document_id,
                            "publication_year": item.publication_year,
                            "problem_code": item.problem_code or "",
                            "paper_code": item.paper_code or "",
                            "private_path": item.private_path,
                            "readiness": item.readiness.value,
                            "evidence_level": (
                                item.evidence_level.value if item.evidence_level is not None else ""
                            ),
                            "page_count": item.page_count or "",
                            "total_characters": (
                                item.total_characters if item.total_characters is not None else ""
                            ),
                            "readable_page_ratio": (
                                item.readable_page_ratio
                                if item.readable_page_ratio is not None
                                else ""
                            ),
                            "issue_codes": ";".join(issue.value for issue in item.issue_codes),
                            "duplicate_private_paths": ";".join(item.duplicate_private_paths),
                            "registered_file_sha256": item.registered_file_sha256,
                            "current_file_sha256": item.current_file_sha256 or "",
                        }
                    )

                for file in report.files:
                    if file.registered_document_ids:
                        continue
                    writer.writerow(
                        {
                            "record_kind": "unregistered",
                            "document_id": "",
                            "publication_year": "",
                            "problem_code": "",
                            "paper_code": "",
                            "private_path": file.private_path,
                            "readiness": "blocked",
                            "evidence_level": "",
                            "page_count": "",
                            "total_characters": "",
                            "readable_page_ratio": "",
                            "issue_codes": "unregistered_pdf",
                            "duplicate_private_paths": ";".join(file.duplicate_private_paths),
                            "registered_file_sha256": "",
                            "current_file_sha256": file.file_sha256,
                        }
                    )

                temp_file.flush()
                os.fsync(temp_file.fileno())
                temp_path = Path(temp_file.name)
            os.replace(temp_path, target)
        finally:
            if temp_path is not None and temp_path.exists():
                temp_path.unlink()

    def _json_path(self, run_id: str) -> Path:
        """Return a safe JSON report path."""

        self._validate_run_id(run_id)
        return self.audit_root / f"{run_id}.json"

    def _csv_path(self, run_id: str) -> Path:
        """Return a safe CSV report path."""

        self._validate_run_id(run_id)
        return self.audit_root / f"{run_id}.csv"

    @staticmethod
    def _validate_run_id(run_id: str) -> None:
        """Reject path-like or malformed audit identifiers."""

        if RUN_ID_RE.fullmatch(run_id) is None:
            raise ValueError(f"invalid run_id: {run_id}")
