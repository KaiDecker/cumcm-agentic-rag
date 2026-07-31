"""Exceptions raised by the PDF ingestion orchestration service."""

from __future__ import annotations


class PdfIngestionPipelineError(Exception):
    """Base exception for PDF ingestion orchestration failures."""


class UnsupportedManifestSourceError(PdfIngestionPipelineError):
    """Raised when a PDF pipeline receives a non-PDF manifest record."""


class ExistingDocumentConflictError(PdfIngestionPipelineError):
    """Raised when an existing document conflicts with manifest metadata."""


class RetryRequiredError(PdfIngestionPipelineError):
    """Raised when an explicitly failed document requires retry opt-in."""


class StaleExtractionArtifactError(PdfIngestionPipelineError):
    """Raised when a stored extraction does not match the registered source."""
