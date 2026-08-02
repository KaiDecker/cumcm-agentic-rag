"""Exceptions raised by private visual-review queue storage."""

from __future__ import annotations


class VisualReviewQueueError(Exception):
    """Base error for visual-review queue operations."""


class VisualReviewQueueCorruptedError(VisualReviewQueueError):
    """Raised when a stored queue cannot be decoded or validated."""
