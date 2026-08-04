"""Atomic private JSONL and CSV storage for visual-review adjudication."""

from __future__ import annotations

import csv
import json
import os
import tempfile
from pathlib import Path

from pydantic import ValidationError

from cumcm_agent.ingestion.visual_adjudication_exceptions import (
    VisualAdjudicationLedgerCorruptedError,
)
from cumcm_agent.ingestion.visual_adjudication_schemas import (
    VisualAdjudicationEvent,
)


class JsonVisualAdjudicationStore:
    """Persist an append-only review ledger beneath the private root."""

    def __init__(
        self,
        private_root: Path,
        *,
        ledger_root: Path | None = None,
    ) -> None:
        self.private_root = private_root.resolve()
        self.ledger_root = (
            ledger_root.resolve()
            if ledger_root is not None
            else self.private_root / "visual_reviews" / "pdf"
        )
        if not self.ledger_root.is_relative_to(self.private_root):
            raise ValueError("ledger_root must be located under private_root")
        self.jsonl_path = self.ledger_root / "review_ledger.jsonl"
        self.csv_path = self.ledger_root / "review_ledger.csv"

    def load(self) -> tuple[VisualAdjudicationEvent, ...]:
        """Load the ledger in persisted append order."""

        if not self.jsonl_path.is_file():
            return ()

        events: list[VisualAdjudicationEvent] = []
        try:
            with self.jsonl_path.open("r", encoding="utf-8") as source:
                for line_number, raw_line in enumerate(source, start=1):
                    if not raw_line.strip():
                        continue
                    try:
                        events.append(VisualAdjudicationEvent.model_validate_json(raw_line))
                    except (json.JSONDecodeError, ValidationError) as exc:
                        raise VisualAdjudicationLedgerCorruptedError(
                            f"invalid visual-review ledger line {line_number}: {self.jsonl_path}"
                        ) from exc
        except (OSError, UnicodeError) as exc:
            raise VisualAdjudicationLedgerCorruptedError(
                f"cannot read visual-review ledger: {self.jsonl_path}"
            ) from exc

        identifiers = [event.event_id for event in events]
        if len(identifiers) != len(set(identifiers)):
            raise VisualAdjudicationLedgerCorruptedError(
                "visual-review ledger contains duplicate event IDs"
            )
        return tuple(events)

    def append(
        self,
        event: VisualAdjudicationEvent,
    ) -> tuple[VisualAdjudicationEvent, bool]:
        """Append one event or return its existing idempotent record."""

        events = list(self.load())
        for existing in events:
            if existing.event_id != event.event_id:
                continue
            if existing.identity_payload() != event.identity_payload():
                raise VisualAdjudicationLedgerCorruptedError(
                    f"event ID collision with different payload: {event.event_id}"
                )
            self.save(events)
            return existing, False

        events.append(event)
        self.save(events)
        return event, True

    def save(
        self,
        events: tuple[VisualAdjudicationEvent, ...] | list[VisualAdjudicationEvent],
    ) -> tuple[Path, Path]:
        """Atomically replace JSONL and CSV views without reordering events."""

        ordered = tuple(events)
        identifiers = [event.event_id for event in ordered]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("visual-review event IDs must be unique")

        self.ledger_root.mkdir(parents=True, exist_ok=True)
        payload = "".join(event.model_dump_json() + "\n" for event in ordered)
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
        events: tuple[VisualAdjudicationEvent, ...],
    ) -> None:
        """Write a spreadsheet-friendly ledger view atomically."""

        fieldnames = [
            "event_id",
            "queue_item_id",
            "document_id",
            "page_number",
            "action",
            "reviewer",
            "reviewed_at",
            "notes",
            "artifact_private_path",
            "artifact_sha256",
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
                for event in events:
                    writer.writerow(
                        {
                            "event_id": event.event_id,
                            "queue_item_id": event.queue_item_id,
                            "document_id": event.document_id,
                            "page_number": event.page_number,
                            "action": event.action.value,
                            "reviewer": event.reviewer,
                            "reviewed_at": event.reviewed_at.isoformat(),
                            "notes": json.dumps(
                                event.notes,
                                ensure_ascii=False,
                                separators=(",", ":"),
                            ),
                            "artifact_private_path": event.artifact_private_path,
                            "artifact_sha256": event.artifact_sha256,
                        }
                    )
                temp_file.flush()
                os.fsync(temp_file.fileno())
                temp_path = Path(temp_file.name)
            os.replace(temp_path, target)
        finally:
            if temp_path is not None and temp_path.exists():
                temp_path.unlink()
