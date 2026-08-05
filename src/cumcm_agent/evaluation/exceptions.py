"""Typed failures for retrieval and Agent evaluation."""

from __future__ import annotations


class EvaluationError(RuntimeError):
    """Base error raised by the evaluation application layer."""


class EvaluationDataError(EvaluationError):
    """Raised when a versioned evaluation set cannot be loaded safely."""


class EvaluationExecutionError(EvaluationError):
    """Raised when the fixed benchmark cannot complete safely."""
