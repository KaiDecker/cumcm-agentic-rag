"""Enumerations for source-document registration."""

from __future__ import annotations

from enum import StrEnum


class DocumentSourceType(StrEnum):
    """Supported original source types."""

    UPLOADED_PDF = "uploaded_pdf"
    WEB_PAGE = "web_page"


class IngestionStatus(StrEnum):
    """Lifecycle state of a registered source document."""

    REGISTERED = "registered"
    EXTRACTING = "extracting"
    EXTRACTED = "extracted"
    FAILED = "failed"
    ARCHIVED = "archived"


class DuplicateField(StrEnum):
    """Fields that can identify duplicate source documents."""

    DOCUMENT_ID = "document_id"
    FILE_SHA256 = "file_sha256"
    SOURCE_URL = "source_url"
    PRIVATE_PATH = "private_path"
