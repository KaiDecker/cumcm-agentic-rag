"""Errors raised by PaperCard review and publication."""

from __future__ import annotations


class PaperCardReviewError(RuntimeError):
    """Base error for private PaperCard review and publication."""


class PaperCardReviewSourceError(PaperCardReviewError):
    """Raised when draft or source provenance is missing, stale, or inconsistent."""


class PaperCardReviewDecisionError(PaperCardReviewError):
    """Raised when a review decision violates the review policy."""


class PaperCardPublicationError(PaperCardReviewError):
    """Raised when a card cannot be published safely."""


class PaperCardReviewLedgerError(PaperCardReviewError):
    """Raised when the private review ledger cannot be loaded safely."""
