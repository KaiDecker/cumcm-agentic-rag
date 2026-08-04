"""Atomic private storage for approved visual-page promotions."""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

from pydantic import ValidationError

from cumcm_agent.ingestion.visual_promotion_exceptions import (
    VisualPromotionArtifactError,
)
from cumcm_agent.ingestion.visual_promotion_schemas import (
    ApprovedVisualPagePromotion,
)

DOCUMENT_ID_RE = re.compile(r"^document_[a-z0-9][a-z0-9._-]*$")


class JsonVisualPromotionStore:
    """Persist the current promoted representation for each approved page."""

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
            else self.private_root / "promoted_pages" / "pdf"
        )
        if not self.artifact_root.is_relative_to(self.private_root):
            raise ValueError("artifact_root must be located under private_root")

    def artifact_path(self, document_id: str, page_number: int) -> Path:
        """Return the stable current-promotion path for one PDF page."""

        if DOCUMENT_ID_RE.fullmatch(document_id) is None:
            raise ValueError(f"invalid document_id: {document_id}")
        if page_number < 1:
            raise ValueError("page_number must be positive")
        return self.artifact_root / document_id / f"page_{page_number:04d}.json"

    def exists(self, document_id: str, page_number: int) -> bool:
        return self.artifact_path(document_id, page_number).is_file()

    def get(self, document_id: str, page_number: int) -> ApprovedVisualPagePromotion:
        path = self.artifact_path(document_id, page_number)
        if not path.is_file():
            raise VisualPromotionArtifactError(f"promoted page not found: {path}")
        try:
            return ApprovedVisualPagePromotion.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError, ValidationError) as exc:
            raise VisualPromotionArtifactError(f"invalid promoted-page artifact: {path}") from exc

    def save(
        self,
        artifact: ApprovedVisualPagePromotion,
        *,
        overwrite: bool = False,
    ) -> Path:
        path = self.artifact_path(artifact.document_id, artifact.page_number)
        if path.exists() and not overwrite:
            raise FileExistsError(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = artifact.model_dump_json(indent=2) + "\n"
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
