"""JSON-backed registry for private PDF and URL source documents."""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

from pydantic import ValidationError

from cumcm_agent.ingestion.enums import DocumentSourceType, DuplicateField
from cumcm_agent.ingestion.exceptions import (
    DocumentAlreadyExistsError,
    DocumentCorruptedError,
    DocumentNotFoundError,
    DuplicateDocumentError,
    InvalidPrivatePathError,
)
from cumcm_agent.ingestion.hashing import sha256_file
from cumcm_agent.ingestion.schemas import (
    DOCUMENT_ID_PATTERN,
    DuplicateMatch,
    SourceDocument,
)

DOCUMENT_ID_RE = re.compile(DOCUMENT_ID_PATTERN)


class JsonDocumentRegistry:
    """Persist source metadata as one validated JSON file per document."""

    def __init__(
        self,
        private_root: Path,
        registry_root: Path | None = None,
    ) -> None:
        self.private_root = private_root.resolve()
        self.registry_root = (
            registry_root.resolve()
            if registry_root is not None
            else self.private_root / "registry" / "documents"
        )

    def register_pdf(
        self,
        *,
        document_id: str,
        file_path: Path,
        publication_year: int,
        contest_name: str | None = None,
        problem_code: str | None = None,
        paper_code: str | None = None,
        title_hint: str | None = None,
    ) -> SourceDocument:
        """Fingerprint and register a PDF already stored under the private root."""

        resolved_path = self._resolve_private_file(file_path)
        if resolved_path.suffix.casefold() != ".pdf":
            raise InvalidPrivatePathError("uploaded source must have a .pdf extension")

        relative_path = resolved_path.relative_to(self.private_root).as_posix()
        document = SourceDocument(
            document_id=document_id,
            source_type=DocumentSourceType.UPLOADED_PDF,
            publication_year=publication_year,
            contest_name=contest_name,
            problem_code=problem_code,
            paper_code=paper_code,
            title_hint=title_hint,
            original_filename=resolved_path.name,
            private_path=relative_path,
            file_sha256=sha256_file(resolved_path),
            file_size_bytes=resolved_path.stat().st_size,
            media_type="application/pdf",
        )
        self.save(document)
        return document

    def register_url(
        self,
        *,
        document_id: str,
        source_url: str,
        publication_year: int,
        contest_name: str | None = None,
        problem_code: str | None = None,
        paper_code: str | None = None,
        title_hint: str | None = None,
    ) -> SourceDocument:
        """Normalize and register a web source without fetching it."""

        document = SourceDocument(
            document_id=document_id,
            source_type=DocumentSourceType.WEB_PAGE,
            publication_year=publication_year,
            contest_name=contest_name,
            problem_code=problem_code,
            paper_code=paper_code,
            title_hint=title_hint,
            source_url=source_url,
        )
        self.save(document)
        return document

    def save(
        self,
        document: SourceDocument,
        *,
        overwrite: bool = False,
        reject_duplicates: bool = True,
    ) -> Path:
        """Validate and atomically persist one document record."""

        target = self._document_path(document.document_id)
        if target.exists() and not overwrite:
            raise DocumentAlreadyExistsError(f"document already exists: {document.document_id}")

        if reject_duplicates:
            exclude_id = document.document_id if overwrite else None
            matches = self.find_duplicates(document, exclude_document_id=exclude_id)
            if matches:
                raise DuplicateDocumentError(matches)

        target.parent.mkdir(parents=True, exist_ok=True)
        payload = document.model_dump_json(indent=2) + "\n"
        temp_path: Path | None = None

        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="\n",
                dir=target.parent,
                prefix=f".{target.name}.",
                suffix=".tmp",
                delete=False,
            ) as temp_file:
                temp_file.write(payload)
                temp_file.flush()
                os.fsync(temp_file.fileno())
                temp_path = Path(temp_file.name)

            os.replace(temp_path, target)
        finally:
            if temp_path is not None and temp_path.exists():
                temp_path.unlink()

        return target

    def get(self, document_id: str) -> SourceDocument:
        """Load and validate a document by ID."""

        path = self._document_path(document_id)
        if not path.is_file():
            raise DocumentNotFoundError(f"document not found: {document_id}")

        try:
            return SourceDocument.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError, ValidationError) as exc:
            raise DocumentCorruptedError(f"invalid registry record: {path}") from exc

    def list_documents(self) -> tuple[SourceDocument, ...]:
        """Return all records ordered by document ID."""

        if not self.registry_root.exists():
            return ()

        return tuple(
            self.get(path.stem) for path in sorted(self.registry_root.glob("document_*.json"))
        )

    def count(self) -> int:
        """Return the number of registered documents."""

        return len(self.list_documents())

    def exists(self, document_id: str) -> bool:
        """Return whether a document ID is already registered."""

        return self._document_path(document_id).is_file()

    def delete(self, document_id: str) -> None:
        """Delete a registry record without deleting its private source file."""

        path = self._document_path(document_id)
        if not path.is_file():
            raise DocumentNotFoundError(f"document not found: {document_id}")
        path.unlink()

    def find_duplicates(
        self,
        candidate: SourceDocument,
        *,
        exclude_document_id: str | None = None,
    ) -> tuple[DuplicateMatch, ...]:
        """Compare stable source identifiers against existing records."""

        matches: list[DuplicateMatch] = []

        for existing in self.list_documents():
            if existing.document_id == exclude_document_id:
                continue

            matched_by: list[DuplicateField] = []
            if existing.document_id == candidate.document_id:
                matched_by.append(DuplicateField.DOCUMENT_ID)

            if candidate.file_sha256 is not None and existing.file_sha256 == candidate.file_sha256:
                matched_by.append(DuplicateField.FILE_SHA256)

            if candidate.source_url is not None and existing.source_url == candidate.source_url:
                matched_by.append(DuplicateField.SOURCE_URL)

            if (
                candidate.private_path is not None
                and existing.private_path == candidate.private_path
            ):
                matched_by.append(DuplicateField.PRIVATE_PATH)

            if matched_by:
                matches.append(
                    DuplicateMatch(
                        matched_document_id=existing.document_id,
                        matched_by=tuple(matched_by),
                    )
                )

        return tuple(matches)

    def _resolve_private_file(self, file_path: Path) -> Path:
        """Resolve a source file while enforcing the private-root boundary."""

        candidate = file_path if file_path.is_absolute() else self.private_root / file_path

        try:
            resolved = candidate.resolve(strict=True)
        except FileNotFoundError as exc:
            raise InvalidPrivatePathError(f"source file does not exist: {file_path}") from exc

        if not resolved.is_file():
            raise InvalidPrivatePathError(f"source path is not a file: {file_path}")

        if not resolved.is_relative_to(self.private_root):
            raise InvalidPrivatePathError("source file must be located under private_root")

        relative_path = resolved.relative_to(self.private_root)
        if not relative_path.parts or relative_path.parts[0] != "uploads":
            raise InvalidPrivatePathError("source file must be located under uploads/")

        return resolved

    def _document_path(self, document_id: str) -> Path:
        """Return the safe JSON path for a validated document ID."""

        if DOCUMENT_ID_RE.fullmatch(document_id) is None:
            raise ValueError(f"invalid document_id: {document_id}")

        return self.registry_root / f"{document_id}.json"
