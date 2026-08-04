"""Atomic private storage for segmentation-aware PaperCard draft artifacts."""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

from pydantic import ValidationError

from cumcm_agent.cards.draft_generation_exceptions import (
    PaperCardDraftArtifactError,
)
from cumcm_agent.cards.draft_generation_schemas import PaperCardDraftArtifact

DOCUMENT_ID_RE = re.compile(r"^document_[a-z0-9][a-z0-9._-]*$")


class JsonPaperCardDraftStore:
    """Persist current private drafts and archive replaced versions."""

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
            else self.private_root / "card_drafts" / "papers"
        )
        if not self.artifact_root.is_relative_to(self.private_root):
            raise ValueError("artifact_root must be located under private_root")
        self.history_root = self.artifact_root / "history"

    def artifact_path(self, document_id: str) -> Path:
        """Return the stable current-draft path for one document."""

        self._validate_document_id(document_id)
        return self.artifact_root / f"{document_id}.json"

    def history_path(self, artifact: PaperCardDraftArtifact) -> Path:
        """Return the immutable archive path for one replaced draft."""

        self._validate_document_id(artifact.document_id)
        return self.history_root / artifact.document_id / f"{artifact.draft_id}.json"

    def exists(self, document_id: str) -> bool:
        """Return whether one current private draft exists."""

        return self.artifact_path(document_id).is_file()

    def get(self, document_id: str) -> PaperCardDraftArtifact:
        """Load and validate one current private draft."""

        path = self.artifact_path(document_id)
        if not path.is_file():
            raise PaperCardDraftArtifactError(f"card draft not found: {path}")
        return self._load(path)

    def save(
        self,
        artifact: PaperCardDraftArtifact,
        *,
        overwrite: bool = False,
    ) -> Path:
        """Atomically save one current draft, archiving any replaced version."""

        path = self.artifact_path(artifact.document_id)
        if path.exists() and not overwrite:
            raise FileExistsError(path)

        if path.exists():
            previous = self._load(path)
            history_path = self.history_path(previous)
            if not history_path.exists():
                self._atomic_write(history_path, previous)

        self._atomic_write(path, artifact)
        return path

    def list_results(self) -> tuple[PaperCardDraftArtifact, ...]:
        """Return all current private drafts ordered by document ID."""

        if not self.artifact_root.exists():
            return ()
        return tuple(
            self.get(path.stem) for path in sorted(self.artifact_root.glob("document_*.json"))
        )

    def delete(self, document_id: str) -> None:
        """Delete only the current private draft, never archived history."""

        path = self.artifact_path(document_id)
        if not path.is_file():
            raise PaperCardDraftArtifactError(f"card draft not found: {path}")
        path.unlink()

    @staticmethod
    def _validate_document_id(document_id: str) -> None:
        if DOCUMENT_ID_RE.fullmatch(document_id) is None:
            raise ValueError(f"invalid document_id: {document_id}")

    @staticmethod
    def _load(path: Path) -> PaperCardDraftArtifact:
        try:
            return PaperCardDraftArtifact.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError, ValidationError) as exc:
            raise PaperCardDraftArtifactError(f"invalid card-draft artifact: {path}") from exc

    @staticmethod
    def _atomic_write(path: Path, artifact: PaperCardDraftArtifact) -> None:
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
