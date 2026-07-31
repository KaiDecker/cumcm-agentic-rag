"""JSONL manifest loading and writing for bulk source registration."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from cumcm_agent.ingestion.exceptions import ManifestValidationError
from cumcm_agent.ingestion.schemas import DocumentImportRecord


def load_jsonl_manifest(path: Path) -> tuple[DocumentImportRecord, ...]:
    """Load a UTF-8 JSONL manifest with line-aware validation errors."""

    records: list[DocumentImportRecord] = []
    seen_ids: dict[str, int] = {}

    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        raise ManifestValidationError(f"cannot read manifest: {path}") from exc

    for line_number, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped:
            continue

        try:
            raw: Any = json.loads(stripped)
            if not isinstance(raw, dict):
                raise TypeError("manifest line must be a JSON object")
            record = DocumentImportRecord.model_validate(raw)
        except (json.JSONDecodeError, TypeError, ValidationError) as exc:
            raise ManifestValidationError(f"invalid manifest line {line_number}: {exc}") from exc

        document_id = record.resolved_document_id
        previous_line = seen_ids.get(document_id)
        if previous_line is not None:
            raise ManifestValidationError(
                f"duplicate document_id {document_id!r} on lines {previous_line} and {line_number}"
            )

        seen_ids[document_id] = line_number
        records.append(record)

    return tuple(records)


def write_jsonl_manifest(
    records: tuple[DocumentImportRecord, ...],
    path: Path,
) -> None:
    """Atomically write normalized manifest records as UTF-8 JSONL."""

    resolved_ids: set[str] = set()
    for record in records:
        document_id = record.resolved_document_id
        if document_id in resolved_ids:
            raise ManifestValidationError(
                f"duplicate document_id in output manifest: {document_id}"
            )
        resolved_ids.add(document_id)

    path.parent.mkdir(parents=True, exist_ok=True)
    payload = "".join(
        json.dumps(record.model_dump(mode="json", exclude_none=True), ensure_ascii=False) + "\n"
        for record in records
    )
    temp_path: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temp_file:
            temp_file.write(payload)
            temp_file.flush()
            os.fsync(temp_file.fileno())
            temp_path = Path(temp_file.name)

        os.replace(temp_path, path)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()
