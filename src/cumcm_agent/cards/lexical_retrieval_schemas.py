"""Typed schemas for deterministic PaperCard lexical retrieval."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from cumcm_agent.cards.enums import EvidenceLevel, PaperKind, ReviewStatus
from cumcm_agent.cards.schemas import CardModel, NonEmptyText, utc_now

LEXICAL_INDEX_SCHEMA_VERSION: Literal["paper-card-lexical-index-v1"] = "paper-card-lexical-index-v1"
LEXICAL_TOKENIZER_VERSION: Literal["unicode-nfkc-cjk-bigram-v1"] = "unicode-nfkc-cjk-bigram-v1"


class LexicalIndexWriteAction(StrEnum):
    """Outcome of a lexical-index build."""

    CREATED = "created"
    UPDATED = "updated"
    REUSED = "reused"


class LexicalIndexState(StrEnum):
    """Freshness state of the persisted lexical index."""

    MISSING = "missing"
    CURRENT = "current"
    STALE = "stale"


class IndexedPaperCard(CardModel):
    """One published or trusted PaperCard represented in the lexical index."""

    card_id: NonEmptyText
    card_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    title: NonEmptyText
    publication_year: int = Field(ge=1800, le=2100)
    available_for_simulation_from: int | None = Field(default=None, ge=1801, le=2101)
    paper_kind: PaperKind
    review_status: ReviewStatus
    contest_name: NonEmptyText | None = None
    problem_code: NonEmptyText | None = None
    evidence_levels: tuple[EvidenceLevel, ...] = ()
    method_names: tuple[NonEmptyText, ...] = ()
    fields: dict[str, tuple[NonEmptyText, ...]]


class PaperCardLexicalIndex(CardModel):
    """Deterministic index derived only from published or trusted PaperCards."""

    schema_version: Literal["paper-card-lexical-index-v1"] = LEXICAL_INDEX_SCHEMA_VERSION
    tokenizer_version: Literal["unicode-nfkc-cjk-bigram-v1"] = LEXICAL_TOKENIZER_VERSION
    index_id: str = Field(pattern=r"^paper_card_lexical_index_[0-9a-f]{64}$")
    corpus_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    configuration_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    document_count: int = Field(ge=0)
    documents: tuple[IndexedPaperCard, ...] = ()
    generated_at: datetime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def validate_document_count_and_order(self) -> Self:
        """Require exact counts, unique IDs, and stable ordering."""

        if self.document_count != len(self.documents):
            raise ValueError("document_count does not match documents")
        card_ids = [document.card_id for document in self.documents]
        if len(card_ids) != len(set(card_ids)):
            raise ValueError("lexical index contains duplicate card IDs")
        if card_ids != sorted(card_ids):
            raise ValueError("lexical index documents must be sorted by card_id")
        return self

    @field_validator("generated_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        """Reject ambiguous naive index timestamps."""

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("generated_at must include timezone information")
        return value


class PaperCardLexicalBuildResult(CardModel):
    """Result of creating, updating, or reusing a lexical index."""

    action: LexicalIndexWriteAction
    index_path: NonEmptyText
    index: PaperCardLexicalIndex


class PaperCardLexicalIndexStatus(CardModel):
    """Current lexical-index freshness relative to the card repository."""

    state: LexicalIndexState
    index_path: NonEmptyText
    stored_index_id: str | None = None
    stored_corpus_sha256: str | None = None
    current_corpus_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    stored_document_count: int | None = Field(default=None, ge=0)
    current_document_count: int = Field(ge=0)


class PaperCardLexicalSearchRequest(CardModel):
    """A lexical query and strict metadata filters."""

    query: NonEmptyText
    limit: int = Field(default=10, ge=1, le=100)
    publication_year_from: int | None = Field(default=None, ge=1800, le=2100)
    publication_year_to: int | None = Field(default=None, ge=1800, le=2100)
    simulation_year: int | None = Field(default=None, ge=1800, le=2101)
    contest_name: NonEmptyText | None = None
    problem_code: NonEmptyText | None = None
    paper_kinds: tuple[PaperKind, ...] = ()
    evidence_levels: tuple[EvidenceLevel, ...] = ()
    methods: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def validate_year_range(self) -> Self:
        """Reject inverted publication-year ranges."""

        if (
            self.publication_year_from is not None
            and self.publication_year_to is not None
            and self.publication_year_to < self.publication_year_from
        ):
            raise ValueError("publication_year_to cannot be smaller than publication_year_from")
        return self


class LexicalFieldContribution(CardModel):
    """Explain how one PaperCard field contributed to a hit score."""

    field: NonEmptyText
    score: float = Field(gt=0.0)
    matched_tokens: tuple[NonEmptyText, ...]


class MethodEvidenceBacklink(CardModel):
    """Evidence locator associated with a matched PaperCard method."""

    method_name: NonEmptyText
    used_for: NonEmptyText
    source_id: str | None = None
    page_start: int | None = Field(default=None, ge=1)
    page_end: int | None = Field(default=None, ge=1)
    section: str | None = None
    source_anchor: str | None = None


class PaperCardLexicalSearchHit(CardModel):
    """One ranked PaperCard with an auditable score explanation."""

    rank: int = Field(ge=1)
    card_id: NonEmptyText
    title: NonEmptyText
    score: float = Field(gt=0.0)
    publication_year: int = Field(ge=1800, le=2100)
    paper_kind: PaperKind
    review_status: ReviewStatus
    contest_name: str | None = None
    problem_code: str | None = None
    field_contributions: tuple[LexicalFieldContribution, ...]
    evidence_backlinks: tuple[MethodEvidenceBacklink, ...] = ()


class PaperCardLexicalSearchResult(CardModel):
    """Ranked response produced from one current lexical index."""

    index_id: NonEmptyText
    corpus_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    query: NonEmptyText
    query_tokens: tuple[NonEmptyText, ...]
    total_candidates: int = Field(ge=0)
    hits: tuple[PaperCardLexicalSearchHit, ...]
