"""Typed failures for private visual-enhancement adjudication."""

from __future__ import annotations


class VisualAdjudicationError(RuntimeError):
    """Base failure for visual adjudication operations."""


class VisualAdjudicationLedgerCorruptedError(VisualAdjudicationError):
    """Stored review history cannot be decoded or validated."""


class VisualAdjudicationItemNotFoundError(VisualAdjudicationError):
    """The requested visual-review queue item does not exist."""


class VisualAdjudicationArtifactMismatchError(VisualAdjudicationError):
    """The visual artifact does not match the current queue identity."""
