"""Typed artifacts for the evidence-grounded Agentic RAG query flow."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from cumcm_agent.cards.enums import EvidenceLevel, PaperKind
from cumcm_agent.cards.schemas import CardModel, NonEmptyText
from cumcm_agent.llm.schemas import LlmProviderName, LlmUsage

AGENT_QUERY_SCHEMA_VERSION: Literal["agentic-rag-query-v1"] = "agentic-rag-query-v1"


class AgentAnswerStatus(StrEnum):
    """Final disposition of one evidence-grounded query."""

    ANSWERED = "answered"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


class AgentQueryStage(StrEnum):
    """LLM-backed stages recorded in query provenance."""

    PLANNING = "planning"
    SYNTHESIS = "synthesis"


class AgentQueryRequest(CardModel):
    """One user question plus strict lexical-retrieval constraints."""

    question: NonEmptyText
    response_language: NonEmptyText = "zh-CN"
    limit_per_query: int = Field(default=5, ge=1, le=20)
    max_search_queries: int = Field(default=3, ge=1, le=5)
    max_evidence_items: int = Field(default=30, ge=1, le=100)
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


class AgentQueryPlan(CardModel):
    """Structured retrieval plan produced before any lexical search."""

    normalized_question: NonEmptyText
    intent: NonEmptyText
    tasks: tuple[NonEmptyText, ...] = Field(min_length=1, max_length=8)
    constraints: tuple[NonEmptyText, ...] = Field(default=(), max_length=12)
    search_queries: tuple[NonEmptyText, ...] = Field(min_length=1, max_length=5)
    expected_methods: tuple[NonEmptyText, ...] = Field(default=(), max_length=12)
    evidence_requirements: tuple[NonEmptyText, ...] = Field(min_length=1, max_length=12)

    @field_validator(
        "tasks",
        "constraints",
        "search_queries",
        "expected_methods",
        "evidence_requirements",
    )
    @classmethod
    def deduplicate_text_items(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        """Preserve order while rejecting duplicate planner items."""

        seen: set[str] = set()
        normalized: list[str] = []
        for item in value:
            key = item.casefold()
            if key in seen:
                continue
            seen.add(key)
            normalized.append(item)
        return tuple(normalized)


class AgentSearchTrace(CardModel):
    """Compact audit record for one lexical search execution."""

    query: NonEmptyText
    index_id: NonEmptyText
    corpus_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    total_candidates: int = Field(ge=0)
    returned_card_ids: tuple[NonEmptyText, ...] = ()


class AgentEvidenceCitation(CardModel):
    """One immutable citation candidate copied from retrieval evidence."""

    citation_id: str = Field(pattern=r"^cite_[0-9a-f]{16}$")
    card_id: NonEmptyText
    title: NonEmptyText
    publication_year: int = Field(ge=1800, le=2100)
    method_name: NonEmptyText
    used_for: NonEmptyText
    source_id: NonEmptyText | None = None
    page_start: int | None = Field(default=None, ge=1)
    page_end: int | None = Field(default=None, ge=1)
    section: NonEmptyText | None = None
    source_anchor: NonEmptyText | None = None

    @model_validator(mode="after")
    def require_navigable_location(self) -> Self:
        """Require at least one source locator for every citable item."""

        if not any(
            (
                self.page_start is not None,
                self.section is not None,
                self.source_anchor is not None,
            )
        ):
            raise ValueError("citation requires a page, section, or source anchor")
        if self.page_end is not None and self.page_start is None:
            raise ValueError("page_end requires page_start")
        if (
            self.page_start is not None
            and self.page_end is not None
            and self.page_end < self.page_start
        ):
            raise ValueError("page_end cannot be smaller than page_start")
        return self


class AgentClaimDraft(CardModel):
    """One model-authored claim that must cite retrieved evidence IDs."""

    claim: NonEmptyText
    citation_ids: tuple[NonEmptyText, ...] = Field(min_length=1, max_length=12)


class AgentMethodDraft(CardModel):
    """One candidate method recommendation with bounded evidence references."""

    method_name: NonEmptyText
    rationale: NonEmptyText
    suitability: NonEmptyText
    risks: tuple[NonEmptyText, ...] = Field(default=(), max_length=12)
    citation_ids: tuple[NonEmptyText, ...] = Field(min_length=1, max_length=12)


class AgentReportDraft(CardModel):
    """Structured synthesis candidate returned by the text model."""

    status: AgentAnswerStatus
    answer_summary: NonEmptyText | None = None
    claims: tuple[AgentClaimDraft, ...] = Field(default=(), max_length=20)
    candidate_methods: tuple[AgentMethodDraft, ...] = Field(default=(), max_length=12)
    comparison: tuple[AgentClaimDraft, ...] = Field(default=(), max_length=20)
    gaps: tuple[NonEmptyText, ...] = Field(default=(), max_length=20)
    next_steps: tuple[NonEmptyText, ...] = Field(default=(), max_length=20)
    refusal_reason: NonEmptyText | None = None

    @model_validator(mode="after")
    def validate_status_payload(self) -> Self:
        """Keep answered and refusal payloads structurally distinct."""

        if self.status is AgentAnswerStatus.ANSWERED:
            if self.answer_summary is None:
                raise ValueError("answered report requires answer_summary")
            if not self.claims:
                raise ValueError("answered report requires at least one cited claim")
            if self.refusal_reason is not None:
                raise ValueError("answered report cannot contain refusal_reason")
        else:
            if self.refusal_reason is None:
                raise ValueError("insufficient_evidence report requires refusal_reason")
            if self.claims or self.candidate_methods or self.comparison:
                raise ValueError("insufficient_evidence report cannot contain supported claims")
        return self


class AgentCitationVerification(CardModel):
    """Local verification result for all model-provided citation references."""

    valid: bool
    referenced_citation_ids: tuple[NonEmptyText, ...] = ()
    errors: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def validate_consistency(self) -> Self:
        """Require errors exactly when verification fails."""

        if self.valid and self.errors:
            raise ValueError("valid citation verification cannot contain errors")
        if not self.valid and not self.errors:
            raise ValueError("invalid citation verification requires errors")
        return self


class AgentModelCall(CardModel):
    """Auditable provider metadata for one structured model call."""

    stage: AgentQueryStage
    request_id: UUID
    provider: LlmProviderName
    model: NonEmptyText
    provider_request_id: NonEmptyText | None = None
    usage: LlmUsage
    attempt_count: int = Field(ge=1)
    latency_ms: int = Field(ge=0)


class AgentFinalReport(CardModel):
    """Only the locally verified report exposed as the final answer."""

    status: AgentAnswerStatus
    answer_summary: NonEmptyText | None = None
    claims: tuple[AgentClaimDraft, ...] = ()
    candidate_methods: tuple[AgentMethodDraft, ...] = ()
    comparison: tuple[AgentClaimDraft, ...] = ()
    gaps: tuple[NonEmptyText, ...] = ()
    next_steps: tuple[NonEmptyText, ...] = ()
    refusal_reason: NonEmptyText | None = None

    @model_validator(mode="after")
    def validate_status_payload(self) -> Self:
        """Prevent inconsistent final answer and refusal payloads."""

        if self.status is AgentAnswerStatus.ANSWERED:
            if self.answer_summary is None or not self.claims:
                raise ValueError("answered final report requires summary and cited claims")
            if self.refusal_reason is not None:
                raise ValueError("answered final report cannot contain refusal_reason")
        else:
            if self.refusal_reason is None:
                raise ValueError("insufficient final report requires refusal_reason")
            if self.claims or self.candidate_methods or self.comparison:
                raise ValueError("insufficient final report cannot contain supported claims")
        return self


class AgentQueryResult(CardModel):
    """Complete verified output of one Agentic RAG query."""

    schema_version: Literal["agentic-rag-query-v1"] = AGENT_QUERY_SCHEMA_VERSION
    request: AgentQueryRequest
    plan: AgentQueryPlan
    searches: tuple[AgentSearchTrace, ...]
    evidence_catalog: tuple[AgentEvidenceCitation, ...]
    citation_verification: AgentCitationVerification
    final_report: AgentFinalReport
    model_calls: tuple[AgentModelCall, ...]
