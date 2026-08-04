"""Typed private artifacts for segmentation-aware PaperCard draft generation."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import PurePosixPath
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from cumcm_agent.cards.enums import MethodRole, ReviewStatus
from cumcm_agent.cards.schemas import PaperCard
from cumcm_agent.ingestion.schemas import DOCUMENT_ID_PATTERN, SHA256_PATTERN
from cumcm_agent.ingestion.segmentation_schemas import CHUNK_ID_PATTERN
from cumcm_agent.llm.schemas import LlmProviderName, LlmUsage, utc_now

NonEmptyText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]

CARD_DRAFT_ID_PATTERN = r"^card_draft_[0-9a-f]{64}$"
PROMPT_VERSION_PATTERN = r"^paper-card-draft-v[0-9]+$"


class CardDraftModel(BaseModel):
    """Strict base configuration for card-draft artifacts."""

    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        str_strip_whitespace=True,
    )


class PaperCardDraftMethod(CardDraftModel):
    """One model-derived method mention with exact supporting chunk IDs."""

    name: NonEmptyText
    normalized_name: NonEmptyText | None = None
    role: MethodRole
    used_for: NonEmptyText
    evidence_chunk_ids: list[str] = Field(min_length=1)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)

    @field_validator("evidence_chunk_ids")
    @classmethod
    def validate_chunk_ids(cls, value: list[str]) -> list[str]:
        """Require unique, syntactically valid evidence chunk IDs."""

        if len(value) != len(set(value)):
            raise ValueError("evidence_chunk_ids must be unique")
        for chunk_id in value:
            if re.fullmatch(CHUNK_ID_PATTERN, chunk_id) is None:
                raise ValueError(f"invalid evidence chunk ID: {chunk_id}")
        return value


class PaperCardDraftContent(CardDraftModel):
    """Semantic PaperCard fields requested from the text model."""

    title: NonEmptyText
    authors: list[NonEmptyText] = Field(default_factory=list)
    summary: str = ""
    keywords: list[NonEmptyText] = Field(default_factory=list)
    problem_types: list[NonEmptyText] = Field(default_factory=list)
    task_types: list[NonEmptyText] = Field(default_factory=list)
    problem_context: str = ""
    research_objective: str = ""
    model_chain: list[NonEmptyText] = Field(default_factory=list)
    methods_used: list[PaperCardDraftMethod] = Field(default_factory=list)
    data_requirements: list[NonEmptyText] = Field(default_factory=list)
    assumptions: list[NonEmptyText] = Field(default_factory=list)
    actual_validation: list[NonEmptyText] = Field(default_factory=list)
    reported_limitations: list[NonEmptyText] = Field(default_factory=list)
    reusable_parts: list[NonEmptyText] = Field(default_factory=list)
    non_transferable_parts: list[NonEmptyText] = Field(default_factory=list)
    competition_subquestions: list[NonEmptyText] = Field(default_factory=list)
    award_level: NonEmptyText | None = None
    research_contributions: list[NonEmptyText] = Field(default_factory=list)
    baselines: list[NonEmptyText] = Field(default_factory=list)
    theoretical_support: list[NonEmptyText] = Field(default_factory=list)

    @field_validator("summary", "problem_context", "research_objective")
    @classmethod
    def normalize_optional_text(cls, value: str) -> str:
        """Normalize optional free-text fields."""

        return value.strip()


class PaperCardDraftArtifact(CardDraftModel):
    """Private generated PaperCard draft bound to exact segmentation provenance."""

    schema_version: Literal["1.0"] = "1.0"
    draft_id: str = Field(pattern=CARD_DRAFT_ID_PATTERN)
    document_id: str = Field(pattern=DOCUMENT_ID_PATTERN)
    card: PaperCard
    card_payload_sha256: str = Field(pattern=SHA256_PATTERN)

    segmentation_artifact_path: NonEmptyText
    segmentation_artifact_sha256: str = Field(pattern=SHA256_PATTERN)
    segmentation_source_extraction_sha256: str = Field(pattern=SHA256_PATTERN)
    segmentation_input_manifest_path: NonEmptyText
    segmentation_input_manifest_id: NonEmptyText
    promoted_page_count: int = Field(ge=0)
    promoted_page_numbers: list[int] = Field(default_factory=list)
    cited_promoted_page_numbers: list[int] = Field(default_factory=list)
    uncited_promoted_page_numbers: list[int] = Field(default_factory=list)

    prompt_version: str = Field(pattern=PROMPT_VERSION_PATTERN)
    generation_input_sha256: str = Field(pattern=SHA256_PATTERN)
    max_input_characters: int = Field(ge=5_000, le=500_000)
    max_output_tokens: int = Field(ge=1, le=131_072)
    included_chunk_ids: list[str] = Field(min_length=1)
    omitted_chunk_count: int = Field(ge=0)

    provider: LlmProviderName
    model: NonEmptyText
    provider_reported_model: NonEmptyText
    request_id: UUID
    usage: LlmUsage = Field(default_factory=LlmUsage)
    generated_at: datetime = Field(default_factory=utc_now)
    warnings: list[NonEmptyText] = Field(default_factory=list)

    @field_validator(
        "card_payload_sha256",
        "segmentation_artifact_sha256",
        "segmentation_source_extraction_sha256",
        "generation_input_sha256",
    )
    @classmethod
    def normalize_sha256(cls, value: str) -> str:
        """Normalize hexadecimal hashes."""

        return value.lower()

    @field_validator("segmentation_artifact_path")
    @classmethod
    def validate_segmentation_path(cls, value: str) -> str:
        """Keep the segmentation reference under the private segmentation root."""

        return _validate_private_json_path(value, ("segmented_text", "pdf"))

    @field_validator("segmentation_input_manifest_path")
    @classmethod
    def validate_manifest_path(cls, value: str) -> str:
        """Keep the input-manifest reference under its private root."""

        return _validate_private_json_path(value, ("segmentation_inputs", "pdf"))

    @field_validator("included_chunk_ids")
    @classmethod
    def validate_included_chunk_ids(cls, value: list[str]) -> list[str]:
        """Require unique, valid included chunk IDs."""

        if len(value) != len(set(value)):
            raise ValueError("included_chunk_ids must be unique")
        for chunk_id in value:
            if re.fullmatch(CHUNK_ID_PATTERN, chunk_id) is None:
                raise ValueError(f"invalid included chunk ID: {chunk_id}")
        return value

    @field_validator(
        "promoted_page_numbers",
        "cited_promoted_page_numbers",
        "uncited_promoted_page_numbers",
    )
    @classmethod
    def validate_page_numbers(cls, value: list[int]) -> list[int]:
        """Require sorted, unique, positive page numbers."""

        if any(page_number < 1 for page_number in value):
            raise ValueError("promoted page numbers must be positive")
        if value != sorted(set(value)):
            raise ValueError("promoted page numbers must be sorted and unique")
        return value

    @field_validator("generated_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        """Reject ambiguous naive timestamps."""

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("generated_at must include timezone information")
        return value

    @model_validator(mode="after")
    def validate_identity(self) -> Self:
        """Verify draft/card identity and deterministic source binding."""

        expected_card_id = card_id_for_document(self.document_id)
        if self.card.card_id != expected_card_id:
            raise ValueError("card_id does not match document_id")
        if self.card.review_status is not ReviewStatus.DRAFT:
            raise ValueError("generated card artifacts must remain draft")
        if not any(source.local_document_id == self.document_id for source in self.card.sources):
            raise ValueError("card sources must reference the draft document_id")
        if self.card_payload_sha256 != sha256_card_payload(self.card):
            raise ValueError("card_payload_sha256 does not match the embedded card")

        promoted = set(self.promoted_page_numbers)
        cited = set(self.cited_promoted_page_numbers)
        uncited = set(self.uncited_promoted_page_numbers)
        if self.promoted_page_numbers:
            if len(self.promoted_page_numbers) != self.promoted_page_count:
                raise ValueError("promoted_page_numbers does not match promoted_page_count")
            if not cited.issubset(promoted) or not uncited.issubset(promoted):
                raise ValueError(
                    "cited and uncited promoted pages must be subsets of promoted pages"
                )
            if cited & uncited or cited | uncited != promoted:
                raise ValueError("cited and uncited promoted pages must partition promoted pages")

        expected_id = build_card_draft_id(
            document_id=self.document_id,
            segmentation_artifact_sha256=self.segmentation_artifact_sha256,
            segmentation_input_manifest_id=self.segmentation_input_manifest_id,
            prompt_version=self.prompt_version,
            provider=self.provider,
            model=self.model,
            max_input_characters=self.max_input_characters,
            max_output_tokens=self.max_output_tokens,
            included_chunk_ids=self.included_chunk_ids,
            generation_input_sha256=self.generation_input_sha256,
        )
        if self.draft_id != expected_id:
            raise ValueError("draft_id does not match generation provenance")
        return self


def card_id_for_document(document_id: str) -> str:
    """Return a stable PaperCard ID for one registered document."""

    prefix = "document_"
    if not document_id.startswith(prefix):
        raise ValueError(f"invalid document_id: {document_id}")
    return f"paper_{document_id[len(prefix) :]}"


def source_id_for_document(document_id: str) -> str:
    """Return a stable PaperSource ID for one registered document."""

    prefix = "document_"
    if not document_id.startswith(prefix):
        raise ValueError(f"invalid document_id: {document_id}")
    return f"source_{document_id[len(prefix) :]}"


def build_card_draft_id(
    *,
    document_id: str,
    segmentation_artifact_sha256: str,
    segmentation_input_manifest_id: str,
    prompt_version: str,
    provider: LlmProviderName,
    model: str,
    max_input_characters: int,
    max_output_tokens: int,
    included_chunk_ids: list[str],
    generation_input_sha256: str,
) -> str:
    """Build a deterministic identity for one model-generation input."""

    payload = {
        "document_id": document_id,
        "generation_input_sha256": generation_input_sha256.lower(),
        "included_chunk_ids": included_chunk_ids,
        "max_input_characters": max_input_characters,
        "max_output_tokens": max_output_tokens,
        "model": model,
        "prompt_version": prompt_version,
        "provider": provider.value,
        "segmentation_artifact_sha256": segmentation_artifact_sha256.lower(),
        "segmentation_input_manifest_id": segmentation_input_manifest_id,
    }
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return f"card_draft_{hashlib.sha256(canonical).hexdigest()}"


def sha256_text(value: str) -> str:
    """Hash normalized UTF-8 text."""

    normalized = value.replace("\r\n", "\n").replace("\r", "\n").strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def sha256_card_payload(card: PaperCard) -> str:
    """Hash one normalized embedded PaperCard payload."""

    payload = card.model_dump(mode="json")
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _validate_private_json_path(value: str, expected_prefix: tuple[str, str]) -> str:
    normalized = value.replace("\\", "/")
    path = PurePosixPath(normalized)
    if (
        path.is_absolute()
        or any(part in {"", ".", ".."} for part in path.parts)
        or path.parts[:2] != expected_prefix
        or path.suffix != ".json"
    ):
        raise ValueError(f"path must be a JSON file under {'/'.join(expected_prefix)}/")
    return path.as_posix()
