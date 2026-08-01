"""Atomic private JSON storage for paper segmentation artifacts."""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

from pydantic import ValidationError

from cumcm_agent.ingestion.segmentation_exceptions import (
    SegmentationAlreadyExistsError,
    SegmentationArtifactCorruptedError,
    SegmentationNotFoundError,
)
from cumcm_agent.ingestion.segmentation_schemas import PaperSegmentationResult

DOCUMENT_ID_RE = re.compile(r"^document_[a-z0-9][a-z0-9._-]*$")


class JsonPaperSegmentationStore:
    """Persist segmentation artifacts beneath the configured private data root."""

    def __init__(
        self,
        private_root: Path,
        *,
        segmentation_root: Path | None = None,
    ) -> None:
        self.private_root = private_root.resolve()
        self.segmentation_root = (
            segmentation_root.resolve()
            if segmentation_root is not None
            else self.private_root / "segmented_text" / "pdf"
        )
        if not self.segmentation_root.is_relative_to(self.private_root):
            raise ValueError("segmentation_root must be located under private_root")

    def save(
        self,
        result: PaperSegmentationResult,
        *,
        overwrite: bool = False,
    ) -> Path:
        """Atomically save one validated segmentation artifact."""

        target = self._artifact_path(result.document_id)
        if target.exists() and not overwrite:
            raise SegmentationAlreadyExistsError(
                f"segmentation already exists: {result.document_id}"
            )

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

    def get(self, document_id: str) -> PaperSegmentationResult:
        """Load and validate one segmentation artifact."""

        path = self._artifact_path(document_id)
        if not path.is_file():
            raise SegmentationNotFoundError(document_id)
        try:
            return PaperSegmentationResult.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError, ValidationError) as exc:
            raise SegmentationArtifactCorruptedError(
                f"invalid segmentation artifact: {path}"
            ) from exc

    def list_results(self) -> tuple[PaperSegmentationResult, ...]:
        """Return all segmentation artifacts ordered by document ID."""

        if not self.segmentation_root.exists():
            return ()
        return tuple(
            self.get(path.stem) for path in sorted(self.segmentation_root.glob("document_*.json"))
        )

    def exists(self, document_id: str) -> bool:
        """Return whether a segmentation artifact exists."""

        return self._artifact_path(document_id).is_file()

    def delete(self, document_id: str) -> None:
        """Delete only the segmentation artifact, never source or extraction data."""

        path = self._artifact_path(document_id)
        if not path.is_file():
            raise SegmentationNotFoundError(document_id)
        path.unlink()

    def _artifact_path(self, document_id: str) -> Path:
        if DOCUMENT_ID_RE.fullmatch(document_id) is None:
            raise ValueError(f"invalid document_id: {document_id}")
        return self.segmentation_root / f"{document_id}.json"
