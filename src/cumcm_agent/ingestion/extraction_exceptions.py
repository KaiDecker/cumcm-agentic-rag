"""Exceptions raised by PDF text extraction and artifact storage."""

from __future__ import annotations


class PdfExtractionError(Exception):
    """Base error for PDF extraction operations."""


class UnsupportedSourceDocumentError(PdfExtractionError):
    """Raised when a source document is not a registered PDF."""


class SourceFileChangedError(PdfExtractionError):
    """Raised when a registered PDF no longer matches its stored hash."""


class UnreadablePdfError(PdfExtractionError):
    """Raised when a PDF cannot be parsed into pages."""


class EncryptedPdfError(PdfExtractionError):
    """Raised when an encrypted PDF cannot be opened without a password."""


class ExtractionArtifactError(PdfExtractionError):
    """Base error for persisted PDF extraction artifacts."""


class ExtractionAlreadyExistsError(ExtractionArtifactError):
    """Raised when an extraction exists and overwrite is disabled."""


class ExtractionNotFoundError(ExtractionArtifactError):
    """Raised when an extraction artifact cannot be found."""


class ExtractionArtifactCorruptedError(ExtractionArtifactError):
    """Raised when an extraction artifact cannot be decoded or validated."""
