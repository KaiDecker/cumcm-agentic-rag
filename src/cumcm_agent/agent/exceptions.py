"""Typed failures for the evidence-grounded Agentic RAG query flow."""

from __future__ import annotations


class AgenticRagError(RuntimeError):
    """Base error raised by the Agentic RAG application layer."""


class AgenticRagPlanningError(AgenticRagError):
    """Raised when a query plan is unusable after structured validation."""


class AgenticRagRetrievalError(AgenticRagError):
    """Raised when the retrieval contract cannot satisfy a query."""


class AgenticRagCitationError(AgenticRagError):
    """Raised when citation verification cannot be completed safely."""
