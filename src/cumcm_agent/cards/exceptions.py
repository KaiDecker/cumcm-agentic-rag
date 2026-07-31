"""Exceptions raised by card repositories."""

from __future__ import annotations

from pathlib import Path

from cumcm_agent.core.exceptions import CumcmAgentError


class CardRepositoryError(CumcmAgentError):
    """Base exception for card persistence failures."""


class CardNotFoundError(CardRepositoryError):
    """Raised when a requested card does not exist."""

    def __init__(self, card_id: str) -> None:
        self.card_id = card_id
        super().__init__(f"paper card not found: {card_id}")


class CardAlreadyExistsError(CardRepositoryError):
    """Raised when a save would overwrite an existing card."""

    def __init__(self, card_id: str, path: Path) -> None:
        self.card_id = card_id
        self.path = path
        super().__init__(f"paper card already exists: {card_id} ({path})")


class CardDataError(CardRepositoryError):
    """Raised when persisted card data is malformed or inconsistent."""

    def __init__(self, path: Path, detail: str) -> None:
        self.path = path
        self.detail = detail
        super().__init__(f"invalid paper-card data at {path}: {detail}")
