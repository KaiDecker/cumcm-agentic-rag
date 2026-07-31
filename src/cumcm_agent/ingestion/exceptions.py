"""Exceptions raised by the document registry and manifest loader."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cumcm_agent.ingestion.schemas import DuplicateMatch


class DocumentRegistryError(Exception):
    """Base error for source-document registration."""


class InvalidPrivatePathError(DocumentRegistryError):
    """Raised when a source file is outside the configured private root."""


class DocumentNotFoundError(DocumentRegistryError):
    """Raised when a registered source document cannot be found."""


class DocumentAlreadyExistsError(DocumentRegistryError):
    """Raised when a document ID already exists and overwrite is disabled."""


class DocumentCorruptedError(DocumentRegistryError):
    """Raised when a registry JSON file cannot be decoded or validated."""


class DuplicateDocumentError(DocumentRegistryError):
    """Raised when document registration matches an existing source."""

    def __init__(self, matches: tuple[DuplicateMatch, ...]) -> None:
        self.matches = matches
        details = "; ".join(
            f"{match.matched_document_id}: {', '.join(field.value for field in match.matched_by)}"
            for match in matches
        )
        super().__init__(f"duplicate source document detected ({details})")


class ManifestError(DocumentRegistryError):
    """Base error for JSONL import manifests."""


class ManifestValidationError(ManifestError):
    """Raised when a manifest line is invalid or internally duplicated."""
