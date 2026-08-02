"""Exceptions for deterministic PDF manifest generation."""

from __future__ import annotations

from cumcm_agent.ingestion.exceptions import ManifestError


class PdfManifestGenerationError(ManifestError):
    """Base error for private PDF manifest generation."""


class ManifestSourceValidationError(PdfManifestGenerationError):
    """Raised when uploaded PDF layout or identity checks fail."""


class ManifestOutputExistsError(PdfManifestGenerationError):
    """Raised when generation would replace an existing manifest."""
