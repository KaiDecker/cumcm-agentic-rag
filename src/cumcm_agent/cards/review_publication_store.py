"""Private append-only review ledger and publication provenance storage."""

from __future__ import annotations

import csv
import json
import os
import tempfile
from pathlib import Path

from pydantic import ValidationError

from cumcm_agent.cards.review_publication_exceptions import PaperCardReviewLedgerError
from cumcm_agent.cards.review_publication_schemas import (
    PaperCardPublicationRecord,
    PaperCardReviewEvent,
)


class JsonPaperCardReviewStore:
    """Persist card-review events as JSONL plus a human-readable CSV projection."""

    def __init__(self, private_root: Path, *, review_root: Path | None = None) -> None:
        self.private_root = private_root.resolve()
        self.review_root = (
            review_root.resolve()
            if review_root is not None
            else self.private_root / "card_reviews" / "papers"
        )
        if not self.review_root.is_relative_to(self.private_root):
            raise ValueError("review_root must be located under private_root")
        self.ledger_path = self.review_root / "ledger.jsonl"
        self.csv_path = self.review_root / "ledger.csv"

    def list_events(self) -> tuple[PaperCardReviewEvent, ...]:
        """Load all valid events in append order."""

        if not self.ledger_path.is_file():
            return ()
        events: list[PaperCardReviewEvent] = []
        try:
            for line_number, line in enumerate(
                self.ledger_path.read_text(encoding="utf-8").splitlines(),
                start=1,
            ):
                if not line.strip():
                    continue
                try:
                    events.append(PaperCardReviewEvent.model_validate_json(line))
                except (ValidationError, json.JSONDecodeError) as exc:
                    raise PaperCardReviewLedgerError(
                        f"invalid card-review event at {self.ledger_path}:{line_number}"
                    ) from exc
        except (OSError, UnicodeError) as exc:
            raise PaperCardReviewLedgerError(
                f"cannot read card-review ledger: {self.ledger_path}"
            ) from exc
        return tuple(events)

    def events_for_document(self, document_id: str) -> tuple[PaperCardReviewEvent, ...]:
        """Return events for one document in append order."""

        return tuple(event for event in self.list_events() if event.document_id == document_id)

    def append(self, event: PaperCardReviewEvent) -> tuple[PaperCardReviewEvent, bool]:
        """Append an event atomically, reusing an identical deterministic event."""

        events = list(self.list_events())
        existing = next((item for item in events if item.event_id == event.event_id), None)
        if existing is not None:
            self._write_csv(events)
            return existing, False
        events.append(event)
        self._write_jsonl(events)
        self._write_csv(events)
        return event, True

    def _write_jsonl(self, events: list[PaperCardReviewEvent]) -> None:
        payload = "".join(event.model_dump_json() + "\n" for event in events)
        self._atomic_write_text(self.ledger_path, payload)

    def _write_csv(self, events: list[PaperCardReviewEvent]) -> None:
        self.csv_path.parent.mkdir(parents=True, exist_ok=True)
        temp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8-sig",
                newline="",
                dir=self.csv_path.parent,
                prefix=f".{self.csv_path.name}.",
                suffix=".tmp",
                delete=False,
            ) as stream:
                writer = csv.DictWriter(
                    stream,
                    fieldnames=[
                        "created_at",
                        "event_id",
                        "document_id",
                        "draft_id",
                        "action",
                        "decision_source",
                        "reviewer",
                        "risk_score",
                        "draft_artifact_sha256",
                        "notes",
                    ],
                )
                writer.writeheader()
                for event in events:
                    writer.writerow(
                        {
                            "created_at": event.created_at.isoformat(),
                            "event_id": event.event_id,
                            "document_id": event.document_id,
                            "draft_id": event.draft_id,
                            "action": event.action.value,
                            "decision_source": event.decision_source.value,
                            "reviewer": event.reviewer,
                            "risk_score": event.verification.risk_score,
                            "draft_artifact_sha256": event.draft_artifact_sha256,
                            "notes": " | ".join(event.notes),
                        }
                    )
                stream.flush()
                os.fsync(stream.fileno())
                temp_path = Path(stream.name)
            os.replace(temp_path, self.csv_path)
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    @staticmethod
    def _atomic_write_text(path: Path, payload: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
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
            ) as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
                temp_path = Path(stream.name)
            os.replace(temp_path, path)
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)


class JsonPaperCardPublicationStore:
    """Persist one current publication provenance record per document."""

    def __init__(self, private_root: Path, *, artifact_root: Path | None = None) -> None:
        self.private_root = private_root.resolve()
        self.artifact_root = (
            artifact_root.resolve()
            if artifact_root is not None
            else self.private_root / "card_publications" / "papers"
        )
        if not self.artifact_root.is_relative_to(self.private_root):
            raise ValueError("artifact_root must be located under private_root")

    def artifact_path(self, document_id: str) -> Path:
        """Return the stable provenance path for one published document."""

        return self.artifact_root / f"{document_id}.json"

    def exists(self, document_id: str) -> bool:
        """Return whether a publication record exists."""

        return self.artifact_path(document_id).is_file()

    def get(self, document_id: str) -> PaperCardPublicationRecord:
        """Load one validated publication record."""

        path = self.artifact_path(document_id)
        if not path.is_file():
            raise PaperCardReviewLedgerError(f"publication record not found: {path}")
        try:
            return PaperCardPublicationRecord.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValidationError, json.JSONDecodeError) as exc:
            raise PaperCardReviewLedgerError(f"invalid publication record: {path}") from exc

    def save(self, record: PaperCardPublicationRecord) -> Path:
        """Atomically create or idempotently reuse an identical record."""

        path = self.artifact_path(record.document_id)
        if path.is_file():
            current = self.get(record.document_id)
            if current == record:
                return path
            raise PaperCardReviewLedgerError(f"different publication record already exists: {path}")
        JsonPaperCardReviewStore._atomic_write_text(
            path,
            record.model_dump_json(indent=2) + "\n",
        )
        return path
