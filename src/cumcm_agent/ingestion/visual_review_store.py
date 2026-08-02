"""Atomic private JSONL and CSV storage for visual-review queues."""

from __future__ import annotations

import csv
import json
import os
import tempfile
from pathlib import Path

from pydantic import ValidationError

from cumcm_agent.ingestion.visual_review_exceptions import (
    VisualReviewQueueCorruptedError,
)
from cumcm_agent.ingestion.visual_review_schemas import VisualReviewQueueItem


class JsonVisualReviewQueueStore:
    """Persist one canonical page-level queue beneath the private data root."""

    def __init__(
        self,
        private_root: Path,
        *,
        queue_root: Path | None = None,
    ) -> None:
        self.private_root = private_root.resolve()
        self.queue_root = (
            queue_root.resolve()
            if queue_root is not None
            else self.private_root / "visual_review" / "pdf"
        )
        if not self.queue_root.is_relative_to(self.private_root):
            raise ValueError("queue_root must be located under private_root")
        self.jsonl_path = self.queue_root / "queue.jsonl"
        self.csv_path = self.queue_root / "queue.csv"

    def load(self) -> tuple[VisualReviewQueueItem, ...]:
        """Load and validate the current JSONL queue in stable order."""

        if not self.jsonl_path.is_file():
            return ()
        items: list[VisualReviewQueueItem] = []
        try:
            with self.jsonl_path.open("r", encoding="utf-8") as source:
                for line_number, raw_line in enumerate(source, start=1):
                    if not raw_line.strip():
                        continue
                    try:
                        items.append(VisualReviewQueueItem.model_validate_json(raw_line))
                    except (json.JSONDecodeError, ValidationError) as exc:
                        raise VisualReviewQueueCorruptedError(
                            f"invalid visual-review queue line {line_number}: {self.jsonl_path}"
                        ) from exc
        except (OSError, UnicodeError) as exc:
            raise VisualReviewQueueCorruptedError(
                f"cannot read visual-review queue: {self.jsonl_path}"
            ) from exc

        identifiers = [item.queue_item_id for item in items]
        if len(identifiers) != len(set(identifiers)):
            raise VisualReviewQueueCorruptedError("visual-review queue contains duplicate IDs")
        return tuple(sorted(items, key=lambda item: item.queue_item_id))

    def save(
        self,
        items: tuple[VisualReviewQueueItem, ...] | list[VisualReviewQueueItem],
    ) -> tuple[Path, Path]:
        """Atomically replace JSONL and CSV views of the validated queue."""

        ordered = tuple(sorted(items, key=lambda item: item.queue_item_id))
        identifiers = [item.queue_item_id for item in ordered]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("visual-review queue item IDs must be unique")

        self.queue_root.mkdir(parents=True, exist_ok=True)
        payload = "".join(item.model_dump_json() + "\n" for item in ordered)
        self._atomic_write_text(self.jsonl_path, payload)
        self._atomic_write_csv(self.csv_path, ordered)
        return self.jsonl_path, self.csv_path

    @staticmethod
    def _atomic_write_text(target: Path, payload: str) -> None:
        """Write UTF-8 text atomically."""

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

    @staticmethod
    def _atomic_write_csv(
        target: Path,
        items: tuple[VisualReviewQueueItem, ...],
    ) -> None:
        """Write a spreadsheet-friendly review view atomically."""

        fieldnames = [
            "queue_item_id",
            "document_id",
            "publication_year",
            "problem_code",
            "paper_code",
            "page_number",
            "page_status",
            "issue_types",
            "status",
            "replacement_character_count",
            "page_character_count",
            "image_count",
            "source_private_path",
            "source_file_sha256",
            "extraction_artifact_sha256",
            "page_warnings",
            "resolution_reason",
            "resolution_notes",
            "updated_at",
        ]
        temp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8-sig",
                newline="",
                dir=target.parent,
                prefix=f".{target.name}.",
                suffix=".tmp",
                delete=False,
            ) as temp_file:
                writer = csv.DictWriter(temp_file, fieldnames=fieldnames)
                writer.writeheader()
                for item in items:
                    writer.writerow(
                        {
                            "queue_item_id": item.queue_item_id,
                            "document_id": item.document_id,
                            "publication_year": item.publication_year,
                            "problem_code": item.problem_code or "",
                            "paper_code": item.paper_code or "",
                            "page_number": item.page_number,
                            "page_status": item.page_status.value,
                            "issue_types": ";".join(issue.value for issue in item.issue_types),
                            "status": item.status.value,
                            "replacement_character_count": (item.replacement_character_count),
                            "page_character_count": item.page_character_count,
                            "image_count": item.image_count,
                            "source_private_path": item.source_private_path,
                            "source_file_sha256": item.source_file_sha256,
                            "extraction_artifact_sha256": (item.extraction_artifact_sha256),
                            "page_warnings": ";".join(item.page_warnings),
                            "resolution_reason": (
                                item.resolution.reason if item.resolution else ""
                            ),
                            "resolution_notes": (
                                ";".join(item.resolution.notes) if item.resolution else ""
                            ),
                            "updated_at": item.updated_at.isoformat(),
                        }
                    )
                temp_file.flush()
                os.fsync(temp_file.fileno())
                temp_path = Path(temp_file.name)
            os.replace(temp_path, target)
        finally:
            if temp_path is not None and temp_path.exists():
                temp_path.unlink()
