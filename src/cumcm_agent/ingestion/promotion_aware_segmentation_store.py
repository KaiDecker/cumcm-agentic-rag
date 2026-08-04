"""Atomic private storage for promotion-aware segmentation input manifests."""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

from pydantic import ValidationError

from cumcm_agent.ingestion.promotion_aware_segmentation_schemas import (
    PromotionAwareSegmentationInputManifest,
)

DOCUMENT_ID_RE = re.compile(r"^document_[a-z0-9][a-z0-9._-]*$")


class SegmentationInputArtifactError(RuntimeError):
    """Raised when a segmentation-input manifest cannot be loaded safely."""


class JsonPromotionAwareSegmentationInputStore:
    """Persist resolved page-source manifests beneath the private data root."""

    def __init__(
        self,
        private_root: Path,
        *,
        artifact_root: Path | None = None,
    ) -> None:
        self.private_root = private_root.resolve()
        self.artifact_root = (
            artifact_root.resolve()
            if artifact_root is not None
            else self.private_root / "segmentation_inputs" / "pdf"
        )
        if not self.artifact_root.is_relative_to(self.private_root):
            raise ValueError("artifact_root must be located under private_root")

    def artifact_path(self, document_id: str) -> Path:
        """Return the stable manifest path for one document."""

        if DOCUMENT_ID_RE.fullmatch(document_id) is None:
            raise ValueError(f"invalid document_id: {document_id}")
        return self.artifact_root / f"{document_id}.json"

    def exists(self, document_id: str) -> bool:
        """Return whether one manifest exists."""

        return self.artifact_path(document_id).is_file()

    def get(self, document_id: str) -> PromotionAwareSegmentationInputManifest:
        """Load and validate one manifest."""

        path = self.artifact_path(document_id)
        if not path.is_file():
            raise SegmentationInputArtifactError(f"segmentation input not found: {path}")
        try:
            return PromotionAwareSegmentationInputManifest.model_validate_json(
                path.read_text(encoding="utf-8")
            )
        except (OSError, UnicodeError, json.JSONDecodeError, ValidationError) as exc:
            raise SegmentationInputArtifactError(
                f"invalid segmentation-input artifact: {path}"
            ) from exc

    def save(
        self,
        manifest: PromotionAwareSegmentationInputManifest,
        *,
        overwrite: bool = False,
    ) -> Path:
        """Atomically save one validated manifest."""

        path = self.artifact_path(manifest.document_id)
        if path.exists() and not overwrite:
            raise FileExistsError(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = manifest.model_dump_json(indent=2) + "\n"
        temp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="\n",
                dir=path.parent,
                prefix=f".{path.name}.",
                suffix=".tmp",
                delete=False,
            ) as temp_file:
                temp_file.write(payload)
                temp_file.flush()
                os.fsync(temp_file.fileno())
                temp_path = Path(temp_file.name)
            os.replace(temp_path, path)
        finally:
            if temp_path is not None and temp_path.exists():
                temp_path.unlink()
        return path

    def list_results(self) -> tuple[PromotionAwareSegmentationInputManifest, ...]:
        """Return manifests ordered by document ID."""

        if not self.artifact_root.exists():
            return ()
        return tuple(
            self.get(path.stem) for path in sorted(self.artifact_root.glob("document_*.json"))
        )

    def delete(self, document_id: str) -> None:
        """Delete only the page-source manifest."""

        path = self.artifact_path(document_id)
        if not path.is_file():
            raise SegmentationInputArtifactError(f"segmentation input not found: {path}")
        path.unlink()
