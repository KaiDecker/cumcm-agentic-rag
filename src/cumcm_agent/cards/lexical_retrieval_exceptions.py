"""Exceptions raised by deterministic PaperCard lexical retrieval."""

from __future__ import annotations

from cumcm_agent.core.exceptions import CumcmAgentError


class PaperCardLexicalRetrievalError(CumcmAgentError):
    """Base exception for PaperCard lexical retrieval failures."""


class PaperCardLexicalIndexError(PaperCardLexicalRetrievalError):
    """Raised when the persisted lexical index is missing or invalid."""


class PaperCardLexicalIndexStaleError(PaperCardLexicalIndexError):
    """Raised when search is attempted against an out-of-date index."""
