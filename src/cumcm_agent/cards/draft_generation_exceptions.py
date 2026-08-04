"""Exceptions raised by segmentation-aware PaperCard draft generation."""

from __future__ import annotations


class PaperCardDraftError(RuntimeError):
    """Base error for private PaperCard draft generation."""


class PaperCardDraftSourceError(PaperCardDraftError):
    """Raised when segmentation or registry provenance is inconsistent."""


class PaperCardDraftOverwriteRequiredError(PaperCardDraftError):
    """Raised when a stale draft exists and explicit replacement was not allowed."""


class PaperCardDraftArtifactError(PaperCardDraftError):
    """Raised when a persisted private draft cannot be loaded safely."""
