"""Atomic private JSON storage for PDF extraction artifacts."""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

from pydantic import ValidationError

from cumcm_agent.ingestion.extraction_exceptions import (
    ExtractionAlreadyExistsError,
    ExtractionArtifactCorruptedError,
    ExtractionNotFoundError,
)
from cumcm_agent.ingestion.extraction_schemas import PdfExtractionResult

DOCUMENT_ID_RE = re.compile(r"^document_[a-z0-9][a-z0-9._-]*$")


class JsonPdfExtractionStore:
    """Persist extraction results under the configured private data root."""

    def __init__(
        self,
        private_root: Path,
        *,
        extraction_root: Path | None = None,
    ) -> None:
        self.private_root = private_root.resolve()
        self.extraction_root = (
            extraction_root.resolve()
            if extraction_root is not None
            else self.private_root / "extracted_text" / "pdf"
        )

        if not self.extraction_root.is_relative_to(self.private_root):
            raise ValueError("extraction_root must be located under private_root")

    def save(
        self,
        result: PdfExtractionResult,
        *,
        overwrite: bool = False,
    ) -> Path:
        """Atomically save one validated extraction artifact."""

        target = self._artifact_path(result.document_id)
        if target.exists() and not overwrite:
            raise ExtractionAlreadyExistsError(f"extraction already exists: {result.document_id}")

        target.parent.mkdir(parents=True, exist_ok=True)
        payload = result.model_dump_json(indent=2) + "\n"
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

    def get(self, document_id: str) -> PdfExtractionResult:
        """Load and validate one extraction artifact."""

        path = self._artifact_path(document_id)
        if not path.is_file():
            raise ExtractionNotFoundError(f"extraction not found: {document_id}")

        try:
            return PdfExtractionResult.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError, ValidationError) as exc:
            raise ExtractionArtifactCorruptedError(f"invalid extraction artifact: {path}") from exc

    def list_results(self) -> tuple[PdfExtractionResult, ...]:
        """Return all extraction artifacts ordered by document ID."""

        if not self.extraction_root.exists():
            return ()

        return tuple(
            self.get(path.stem) for path in sorted(self.extraction_root.glob("document_*.json"))
        )

    def exists(self, document_id: str) -> bool:
        """Return whether an extraction artifact exists."""

        return self._artifact_path(document_id).is_file()

    def delete(self, document_id: str) -> None:
        """Delete only the extraction artifact, never the original PDF."""

        path = self._artifact_path(document_id)
        if not path.is_file():
            raise ExtractionNotFoundError(f"extraction not found: {document_id}")
        path.unlink()

    def _artifact_path(self, document_id: str) -> Path:
        """Return a safe artifact path for a validated document ID."""

        if DOCUMENT_ID_RE.fullmatch(document_id) is None:
            raise ValueError(f"invalid document_id: {document_id}")

        return self.extraction_root / f"{document_id}.json"
