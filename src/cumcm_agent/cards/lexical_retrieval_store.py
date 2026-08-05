"""Atomic JSON persistence for the private PaperCard lexical index."""

from __future__ import annotations

import json
import os
from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError

from cumcm_agent.cards.lexical_retrieval_exceptions import PaperCardLexicalIndexError
from cumcm_agent.cards.lexical_retrieval_schemas import PaperCardLexicalIndex


class JsonPaperCardLexicalIndexStore:
    """Persist one private, rebuildable PaperCard lexical index."""

    def __init__(self, private_root: str | Path) -> None:
        self.private_root = Path(private_root).resolve()
        self.index_path = self.private_root / "retrieval" / "paper_cards" / "index.json"

    def exists(self) -> bool:
        """Return whether an index artifact currently exists."""

        return self.index_path.is_file()

    def load(self) -> PaperCardLexicalIndex:
        """Load and validate the current index artifact."""

        if not self.index_path.is_file():
            raise PaperCardLexicalIndexError(f"lexical index not found: {self.index_path}")
        try:
            return PaperCardLexicalIndex.model_validate_json(
                self.index_path.read_text(encoding="utf-8")
            )
        except (OSError, UnicodeError, ValidationError, json.JSONDecodeError) as exc:
            raise PaperCardLexicalIndexError(
                f"invalid PaperCard lexical index: {self.index_path}"
            ) from exc

    def save(self, index: PaperCardLexicalIndex) -> Path:
        """Atomically create or replace the current index artifact."""

        payload = index.model_dump_json(indent=2) + "\n"
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = self.index_path.with_name(f".{self.index_path.name}.{uuid4().hex}.tmp")
        try:
            with temporary_path.open("w", encoding="utf-8", newline="\n") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary_path, self.index_path)
        except OSError as exc:
            raise PaperCardLexicalIndexError(
                f"could not persist PaperCard lexical index: {self.index_path}"
            ) from exc
        finally:
            temporary_path.unlink(missing_ok=True)
        return self.index_path
