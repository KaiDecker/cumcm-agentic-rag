# ruff: noqa: RUF001
"""Deterministic manifest generation for convention-based private PDF corpora."""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path

from cumcm_agent.ingestion.hashing import sha256_file
from cumcm_agent.ingestion.manifest import write_jsonl_manifest
from cumcm_agent.ingestion.manifest_generation_exceptions import (
    ManifestOutputExistsError,
    ManifestSourceValidationError,
)
from cumcm_agent.ingestion.manifest_generation_schemas import (
    PdfManifestCandidate,
    PdfManifestGenerationResult,
    PdfManifestIssue,
    PdfManifestIssueCode,
)
from cumcm_agent.ingestion.schemas import DocumentImportRecord

_FILENAME_RE = re.compile(
    r"^[（(]\s*(?P<paper_code>[A-Za-z][A-Za-z0-9_-]*)\s*[）)]"
    r"\s*(?P<title>.+?)\s*\.pdf$",
    re.IGNORECASE,
)
_YEAR_RE = re.compile(r"^\d{4}$")
_PROBLEM_RE = re.compile(r"^[A-Za-z]$")
_NATURAL_PART_RE = re.compile(r"\d+")


class PdfManifestGenerator:
    """Inspect ``uploads/<year>/<problem>/(<code>)<title>.pdf`` files."""

    def __init__(self, private_root: Path) -> None:
        self.private_root = private_root.resolve()
        self.uploads_root = self.private_root / "uploads"

    def inspect(
        self,
        *,
        start_year: int,
        end_year: int,
        contest_name: str = "CUMCM",
    ) -> PdfManifestGenerationResult:
        """Validate the upload tree and create normalized manifest candidates."""

        if end_year < start_year:
            raise ValueError("end_year cannot be earlier than start_year")

        pdf_paths = tuple(self._iter_pdf_paths())
        skipped = 0
        issues: list[PdfManifestIssue] = []
        candidates: list[PdfManifestCandidate] = []

        for source_path in pdf_paths:
            relative = source_path.relative_to(self.private_root).as_posix()
            parts = source_path.relative_to(self.uploads_root).parts
            if len(parts) != 3:
                year = self._year_from_parts(parts)
                if year is not None and not start_year <= year <= end_year:
                    skipped += 1
                    continue
                issues.append(
                    self._issue(
                        PdfManifestIssueCode.INVALID_LAYOUT,
                        relative,
                        "expected uploads/<year>/<problem>/<filename>.pdf",
                    )
                )
                continue

            year_text, problem_text, _ = parts
            if _YEAR_RE.fullmatch(year_text) is None:
                issues.append(
                    self._issue(
                        PdfManifestIssueCode.INVALID_YEAR_DIRECTORY,
                        relative,
                        "year directory must contain exactly four digits",
                    )
                )
                continue

            year = int(year_text)
            if not start_year <= year <= end_year:
                skipped += 1
                continue

            if _PROBLEM_RE.fullmatch(problem_text) is None:
                issues.append(
                    self._issue(
                        PdfManifestIssueCode.INVALID_PROBLEM_DIRECTORY,
                        relative,
                        "problem directory must be one ASCII letter",
                    )
                )
                continue

            filename_match = _FILENAME_RE.fullmatch(source_path.name)
            if filename_match is None:
                issues.append(
                    self._issue(
                        PdfManifestIssueCode.INVALID_FILENAME,
                        relative,
                        "filename must match (<paper_code>)<title>.pdf",
                    )
                )
                continue

            folder_problem_code = problem_text.upper()
            paper_code = filename_match.group("paper_code").upper()
            title_hint = filename_match.group("title").strip()
            if paper_code[0] != folder_problem_code:
                issues.append(
                    self._issue(
                        PdfManifestIssueCode.FOLDER_CODE_MISMATCH,
                        relative,
                        f"folder {folder_problem_code!r} does not match paper code {paper_code!r}",
                    )
                )
                continue

            record = DocumentImportRecord(
                publication_year=year,
                contest_name=contest_name,
                problem_code=folder_problem_code,
                paper_code=paper_code,
                title_hint=title_hint,
                pdf_path=relative,
            )
            candidates.append(
                PdfManifestCandidate(
                    relative_path=relative,
                    file_sha256=sha256_file(source_path),
                    file_size_bytes=source_path.stat().st_size,
                    record=record,
                )
            )

        candidates.sort(key=self._candidate_sort_key)
        duplicate_issues = self._duplicate_issues(candidates)
        duplicate_paths = {
            path
            for issue in duplicate_issues
            for path in (issue.relative_path, *issue.related_paths)
        }
        issues.extend(duplicate_issues)
        if duplicate_paths:
            candidates = [
                candidate
                for candidate in candidates
                if candidate.relative_path not in duplicate_paths
            ]

        selected_count = len(candidates) + len({issue.relative_path for issue in issues})
        issues.sort(key=lambda issue: (issue.relative_path.casefold(), issue.code.value))
        return PdfManifestGenerationResult(
            start_year=start_year,
            end_year=end_year,
            scanned_pdf_count=len(pdf_paths),
            selected_pdf_count=selected_count,
            skipped_out_of_range_count=skipped,
            candidates=tuple(candidates),
            issues=tuple(issues),
        )

    def generate(
        self,
        *,
        start_year: int,
        end_year: int,
        output_path: Path,
        contest_name: str = "CUMCM",
        overwrite: bool = False,
    ) -> PdfManifestGenerationResult:
        """Inspect the corpus and atomically write a validated JSONL manifest."""

        result = self.inspect(
            start_year=start_year,
            end_year=end_year,
            contest_name=contest_name,
        )
        self.write(result, output_path=output_path, overwrite=overwrite)
        return result

    def write(
        self,
        result: PdfManifestGenerationResult,
        *,
        output_path: Path,
        overwrite: bool = False,
    ) -> Path:
        """Write a previously inspected valid result without rescanning PDFs."""

        if not result.is_valid:
            raise ManifestSourceValidationError(
                f"cannot generate manifest: {len(result.issues)} source validation issue(s)"
            )

        resolved_output = self._resolve_output_path(output_path)
        if resolved_output.exists() and not overwrite:
            raise ManifestOutputExistsError(
                f"manifest already exists; pass overwrite=True to replace it: {resolved_output}"
            )
        write_jsonl_manifest(result.records, resolved_output)
        return resolved_output

    def _iter_pdf_paths(self) -> Iterable[Path]:
        """Yield all PDF files under uploads in portable deterministic order."""

        if not self.uploads_root.exists():
            return ()
        paths = (
            path
            for path in self.uploads_root.rglob("*")
            if path.is_file() and path.suffix.casefold() == ".pdf"
        )
        return tuple(sorted(paths, key=lambda path: path.as_posix().casefold()))

    def _resolve_output_path(self, output_path: Path) -> Path:
        """Resolve an output path and keep it inside the private root."""

        candidate = output_path if output_path.is_absolute() else self.private_root / output_path
        resolved = candidate.resolve()
        if not resolved.is_relative_to(self.private_root):
            raise ValueError("manifest output_path must be located under private_root")
        return resolved

    @staticmethod
    def _year_from_parts(parts: tuple[str, ...]) -> int | None:
        """Return a leading year directory when one can be parsed safely."""

        if not parts or _YEAR_RE.fullmatch(parts[0]) is None:
            return None
        return int(parts[0])

    @staticmethod
    def _issue(
        code: PdfManifestIssueCode,
        relative_path: str,
        message: str,
        *,
        related_paths: tuple[str, ...] = (),
    ) -> PdfManifestIssue:
        """Create one normalized issue."""

        return PdfManifestIssue(
            code=code,
            relative_path=relative_path,
            message=message,
            related_paths=related_paths,
        )

    @classmethod
    def _candidate_sort_key(cls, candidate: PdfManifestCandidate) -> tuple[int, str, str, str]:
        """Sort records by year, problem, natural paper code, and path."""

        record = candidate.record
        return (
            record.publication_year,
            record.problem_code or "",
            cls._natural_key(record.paper_code or ""),
            candidate.relative_path.casefold(),
        )

    @staticmethod
    def _natural_key(value: str) -> str:
        """Return a stable string key that orders numeric code fragments naturally."""

        return _NATURAL_PART_RE.sub(
            lambda match: match.group(0).zfill(20),
            value.casefold(),
        )

    @classmethod
    def _duplicate_issues(
        cls,
        candidates: list[PdfManifestCandidate],
    ) -> list[PdfManifestIssue]:
        """Detect duplicate document identities and duplicate file bytes."""

        by_document_id: dict[str, list[PdfManifestCandidate]] = defaultdict(list)
        by_hash: dict[str, list[PdfManifestCandidate]] = defaultdict(list)
        for candidate in candidates:
            by_document_id[candidate.record.resolved_document_id].append(candidate)
            by_hash[candidate.file_sha256].append(candidate)

        issues: list[PdfManifestIssue] = []
        issues.extend(
            cls._issues_for_groups(
                by_document_id.values(),
                PdfManifestIssueCode.DUPLICATE_DOCUMENT_ID,
                "multiple files resolve to the same document_id",
            )
        )
        issues.extend(
            cls._issues_for_groups(
                by_hash.values(),
                PdfManifestIssueCode.DUPLICATE_FILE_CONTENT,
                "multiple files have identical PDF bytes",
            )
        )
        return issues

    @classmethod
    def _issues_for_groups(
        cls,
        groups: Iterable[list[PdfManifestCandidate]],
        code: PdfManifestIssueCode,
        message: str,
    ) -> list[PdfManifestIssue]:
        """Create one issue per member of every duplicate group."""

        issues: list[PdfManifestIssue] = []
        for group in groups:
            if len(group) < 2:
                continue
            paths = tuple(sorted(item.relative_path for item in group))
            for path in paths:
                issues.append(
                    cls._issue(
                        code,
                        path,
                        message,
                        related_paths=tuple(other for other in paths if other != path),
                    )
                )
        return issues
