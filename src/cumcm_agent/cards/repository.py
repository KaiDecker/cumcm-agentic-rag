"""JSON-backed persistence for paper cards."""

from __future__ import annotations

import json
import os
from collections.abc import Iterable
from pathlib import Path
from typing import Protocol
from uuid import uuid4

from pydantic import ValidationError

from cumcm_agent.cards.deduplication import DuplicateReport, find_duplicate_cards
from cumcm_agent.cards.enums import PaperKind
from cumcm_agent.cards.exceptions import (
    CardAlreadyExistsError,
    CardDataError,
    CardNotFoundError,
)
from cumcm_agent.cards.filters import CardQuery
from cumcm_agent.cards.schemas import PaperCard


class PaperCardRepository(Protocol):
    """Persistence interface used by ingestion and retrieval services."""

    def save(self, card: PaperCard, *, overwrite: bool = False) -> Path:
        """Persist one card and return its storage path."""

        ...

    def get(self, card_id: str) -> PaperCard:
        """Load one card by identifier."""

        ...

    def list_cards(self, query: CardQuery | None = None) -> list[PaperCard]:
        """Load cards matching an optional query."""

        ...

    def delete(self, card_id: str) -> None:
        """Delete one card by identifier."""

        ...

    def find_duplicates(self, candidate: PaperCard) -> DuplicateReport:
        """Find existing cards that may represent the same paper."""

        ...


class JsonPaperCardRepository:
    """Store validated paper cards as human-readable UTF-8 JSON files."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()

    def save(self, card: PaperCard, *, overwrite: bool = False) -> Path:
        """Atomically persist a paper card in its canonical directory."""

        existing_path = self._find_path_by_id(card.card_id)
        if existing_path is not None and not overwrite:
            raise CardAlreadyExistsError(card.card_id, existing_path)

        target_path = self._canonical_path(card)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        self._atomic_write(target_path, card)

        if existing_path is not None and existing_path != target_path:
            existing_path.unlink(missing_ok=True)
            self._remove_empty_parents(existing_path.parent)

        return target_path

    def get(self, card_id: str) -> PaperCard:
        """Load a paper card by identifier."""

        path = self._find_path_by_id(card_id)
        if path is None:
            raise CardNotFoundError(card_id)
        return self._load_path(path)

    def list_cards(self, query: CardQuery | None = None) -> list[PaperCard]:
        """Load all valid paper cards matching an optional query."""

        cards: list[PaperCard] = []
        seen_ids: dict[str, Path] = {}

        for path in self._iter_card_paths():
            card = self._load_path(path)
            previous_path = seen_ids.get(card.card_id)
            if previous_path is not None:
                raise CardDataError(
                    path,
                    f"duplicate card_id {card.card_id!r}; already loaded from {previous_path}",
                )
            seen_ids[card.card_id] = path

            if query is None or query.matches(card):
                cards.append(card)

        cards.sort(key=lambda card: (card.publication_year, card.card_id))
        return cards

    def delete(self, card_id: str) -> None:
        """Delete one card and remove empty canonical directories."""

        path = self._find_path_by_id(card_id)
        if path is None:
            raise CardNotFoundError(card_id)

        path.unlink()
        self._remove_empty_parents(path.parent)

    def find_duplicates(self, candidate: PaperCard) -> DuplicateReport:
        """Compare a candidate with all persisted cards except itself."""

        return find_duplicate_cards(
            candidate,
            self.list_cards(),
            exclude_card_id=candidate.card_id,
        )

    def count(self, query: CardQuery | None = None) -> int:
        """Return the number of cards matching an optional query."""

        return len(self.list_cards(query))

    def _canonical_path(self, card: PaperCard) -> Path:
        category = (
            "competition" if card.paper_kind is PaperKind.COMPETITION_SOLUTION else "academic"
        )
        path = self.root / "papers" / category / str(card.publication_year) / f"{card.card_id}.json"
        return self._ensure_within_root(path)

    def _find_path_by_id(self, card_id: str) -> Path | None:
        matches = [path for path in self._iter_card_paths() if path.name == f"{card_id}.json"]

        if len(matches) > 1:
            raise CardDataError(
                matches[1],
                f"multiple JSON files use card_id filename {card_id!r}",
            )
        return matches[0] if matches else None

    def _iter_card_paths(self) -> Iterable[Path]:
        papers_root = self.root / "papers"
        if not papers_root.exists():
            return ()

        paths: list[Path] = []
        for path in papers_root.rglob("*.json"):
            if path.is_file():
                paths.append(self._ensure_within_root(path))
        return tuple(sorted(paths))

    def _load_path(self, path: Path) -> PaperCard:
        try:
            raw = path.read_text(encoding="utf-8")
            card = PaperCard.model_validate_json(raw)
        except (OSError, UnicodeError, ValidationError, json.JSONDecodeError) as error:
            raise CardDataError(path, str(error)) from error

        expected_filename = f"{card.card_id}.json"
        if path.name != expected_filename:
            raise CardDataError(
                path,
                f"filename must be {expected_filename!r} for card_id {card.card_id!r}",
            )
        return card

    def _atomic_write(self, target_path: Path, card: PaperCard) -> None:
        payload = (
            json.dumps(
                card.model_dump(mode="json"),
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
            + "\n"
        )

        temporary_path = target_path.with_name(f".{target_path.name}.{uuid4().hex}.tmp")

        try:
            with temporary_path.open("w", encoding="utf-8", newline="\n") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary_path, target_path)
        finally:
            temporary_path.unlink(missing_ok=True)

    def _remove_empty_parents(self, directory: Path) -> None:
        current = directory
        while current != self.root:
            try:
                current.rmdir()
            except OSError:
                break
            current = current.parent

    def _ensure_within_root(self, path: Path) -> Path:
        resolved = path.resolve()
        if not resolved.is_relative_to(self.root):
            raise CardDataError(path, "resolved path escapes repository root")
        return resolved
