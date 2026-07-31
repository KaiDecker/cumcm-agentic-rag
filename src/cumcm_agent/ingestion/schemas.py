"""Typed schemas for source-document registration."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import PurePosixPath
from typing import Annotated, Literal, Self
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from cumcm_agent.ingestion.enums import (
    DocumentSourceType,
    DuplicateField,
    IngestionStatus,
)

NonEmptyText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]

DOCUMENT_ID_PATTERN = r"^document_[a-z0-9][a-z0-9._-]*$"
SHA256_PATTERN = r"^[0-9a-fA-F]{64}$"
WINDOWS_DRIVE_PATTERN = re.compile(r"^[a-zA-Z]:")


def utc_now() -> datetime:
    """Return the current timezone-aware UTC time."""

    return datetime.now(UTC)


def normalize_private_path(value: str) -> str:
    """Normalize and validate a path relative to ``data/private``."""

    normalized = value.strip().replace("\\", "/")

    if not normalized or "\x00" in normalized:
        raise ValueError("private_path cannot be empty")

    if normalized.startswith("/") or WINDOWS_DRIVE_PATTERN.match(normalized):
        raise ValueError("private_path must be relative to the private data root")

    path = PurePosixPath(normalized)

    if any(part in {"", ".", ".."} for part in path.parts):
        raise ValueError("private_path cannot contain empty, dot, or parent segments")

    if not path.parts or path.parts[0] != "uploads":
        raise ValueError("private_path must be located under uploads/")

    return path.as_posix()


def normalize_http_url(value: str) -> str:
    """Normalize an HTTP(S) URL for stable duplicate detection."""

    raw = value.strip()
    parts = urlsplit(raw)

    if parts.scheme.lower() not in {"http", "https"}:
        raise ValueError("source_url must use http or https")

    if parts.username is not None or parts.password is not None:
        raise ValueError("source_url cannot contain credentials")

    hostname = parts.hostname
    if hostname is None:
        raise ValueError("source_url requires a hostname")

    host = hostname.encode("idna").decode("ascii").lower()

    try:
        port = parts.port
    except ValueError as exc:
        raise ValueError("source_url contains an invalid port") from exc

    scheme = parts.scheme.lower()
    default_port = (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
    netloc = host if port is None or default_port else f"{host}:{port}"

    path = parts.path or "/"
    if path != "/":
        path = path.rstrip("/")

    query_items = parse_qsl(parts.query, keep_blank_values=True)
    query = urlencode(sorted(query_items), doseq=True)

    return urlunsplit((scheme, netloc, path, query, ""))


class DocumentModel(BaseModel):
    """Base Pydantic configuration for ingestion models."""

    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        str_strip_whitespace=True,
    )


class SourceDocument(DocumentModel):
    """Metadata for one registered PDF or web source."""

    schema_version: Literal["1.0"] = "1.0"
    document_id: str = Field(pattern=DOCUMENT_ID_PATTERN)
    source_type: DocumentSourceType
    status: IngestionStatus = IngestionStatus.REGISTERED

    publication_year: int = Field(ge=1800, le=2100)
    contest_name: NonEmptyText | None = None
    problem_code: str | None = Field(default=None, pattern=r"^[A-Z][A-Z0-9_-]*$")
    paper_code: str | None = Field(default=None, pattern=r"^[A-Z0-9][A-Z0-9_-]*$")
    title_hint: NonEmptyText | None = None

    original_filename: str | None = None
    private_path: str | None = None
    source_url: str | None = None

    file_sha256: str | None = Field(default=None, pattern=SHA256_PATTERN)
    file_size_bytes: int | None = Field(default=None, gt=0)
    media_type: NonEmptyText | None = None

    registered_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    warnings: list[NonEmptyText] = Field(default_factory=list)

    @field_validator("original_filename")
    @classmethod
    def validate_original_filename(cls, value: str | None) -> str | None:
        """Require a plain filename without directory components."""

        if value is None:
            return None

        normalized = value.strip()
        if not normalized:
            raise ValueError("original_filename cannot be empty")

        if "/" in normalized or "\\" in normalized or normalized in {".", ".."}:
            raise ValueError("original_filename must not contain a directory path")

        return normalized

    @field_validator("private_path")
    @classmethod
    def validate_private_path(cls, value: str | None) -> str | None:
        """Normalize private paths into portable POSIX form."""

        return normalize_private_path(value) if value is not None else None

    @field_validator("source_url")
    @classmethod
    def validate_source_url(cls, value: str | None) -> str | None:
        """Normalize web URLs before persistence and comparison."""

        return normalize_http_url(value) if value is not None else None

    @field_validator("file_sha256")
    @classmethod
    def normalize_sha256(cls, value: str | None) -> str | None:
        """Normalize hexadecimal file hashes to lowercase."""

        return value.lower() if value is not None else None

    @field_validator("registered_at", "updated_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        """Reject ambiguous naive timestamps."""

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("document timestamps must include timezone information")

        return value

    @model_validator(mode="after")
    def validate_source_fields(self) -> Self:
        """Require source-specific fields and prevent mixed source records."""

        if self.updated_at < self.registered_at:
            raise ValueError("updated_at cannot be earlier than registered_at")

        if self.source_type is DocumentSourceType.UPLOADED_PDF:
            required_values = {
                "original_filename": self.original_filename,
                "private_path": self.private_path,
                "file_sha256": self.file_sha256,
                "file_size_bytes": self.file_size_bytes,
                "media_type": self.media_type,
            }
            missing = [name for name, value in required_values.items() if value is None]
            if missing:
                raise ValueError("uploaded_pdf documents require " + ", ".join(missing))

            if self.source_url is not None:
                raise ValueError("uploaded_pdf documents cannot contain source_url")

            if self.media_type != "application/pdf":
                raise ValueError("uploaded_pdf media_type must be application/pdf")

            if self.original_filename is not None and not self.original_filename.lower().endswith(
                ".pdf"
            ):
                raise ValueError("uploaded_pdf original_filename must end with .pdf")

        if self.source_type is DocumentSourceType.WEB_PAGE:
            if self.source_url is None:
                raise ValueError("web_page documents require source_url")

            file_values = (
                self.original_filename,
                self.private_path,
                self.file_sha256,
                self.file_size_bytes,
                self.media_type,
            )
            if any(value is not None for value in file_values):
                raise ValueError("web_page documents cannot contain PDF file fields")

        return self


class DocumentImportRecord(DocumentModel):
    """One JSONL manifest entry for a PDF or URL source."""

    document_id: str | None = Field(default=None, pattern=DOCUMENT_ID_PATTERN)
    publication_year: int = Field(ge=1800, le=2100)
    contest_name: NonEmptyText | None = None
    problem_code: str | None = Field(default=None, pattern=r"^[A-Z][A-Z0-9_-]*$")
    paper_code: str | None = Field(default=None, pattern=r"^[A-Z0-9][A-Z0-9_-]*$")
    title_hint: NonEmptyText | None = None
    pdf_path: str | None = None
    source_url: str | None = None

    @field_validator("pdf_path")
    @classmethod
    def validate_pdf_path(cls, value: str | None) -> str | None:
        """Normalize manifest paths relative to ``data/private``."""

        return normalize_private_path(value) if value is not None else None

    @field_validator("source_url")
    @classmethod
    def validate_manifest_url(cls, value: str | None) -> str | None:
        """Normalize manifest URLs consistently with source documents."""

        return normalize_http_url(value) if value is not None else None

    @model_validator(mode="after")
    def validate_source_choice(self) -> Self:
        """Require exactly one source and enough metadata for a stable ID."""

        if (self.pdf_path is None) == (self.source_url is None):
            raise ValueError("manifest entry requires exactly one of pdf_path or source_url")

        if self.document_id is None and self.paper_code is None:
            raise ValueError("document_id or paper_code is required")

        return self

    @property
    def resolved_document_id(self) -> str:
        """Return an explicit or deterministic competition document ID."""

        if self.document_id is not None:
            return self.document_id

        if self.paper_code is None:
            raise RuntimeError("validated manifest record has no stable identifier")

        return f"document_{self.publication_year}_{self.paper_code.casefold()}"

    @property
    def source_type(self) -> DocumentSourceType:
        """Infer source type from the selected manifest field."""

        if self.pdf_path is not None:
            return DocumentSourceType.UPLOADED_PDF
        return DocumentSourceType.WEB_PAGE


class DuplicateMatch(DocumentModel):
    """One existing registry record matched by duplicate fields."""

    matched_document_id: str = Field(pattern=DOCUMENT_ID_PATTERN)
    matched_by: tuple[DuplicateField, ...] = Field(min_length=1)
