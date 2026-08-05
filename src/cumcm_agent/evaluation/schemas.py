"""Typed schemas for deterministic retrieval and Agent evaluation."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from cumcm_agent.agent.schemas import AgentAnswerStatus, AgentQueryPlan, AgentQueryRequest
from cumcm_agent.cards.enums import EvidenceLevel, PaperKind, ReviewStatus
from cumcm_agent.cards.schemas import CardModel, NonEmptyText

EVALUATION_SET_SCHEMA_VERSION: Literal["retrieval-agent-evaluation-set-v1"] = (
    "retrieval-agent-evaluation-set-v1"
)
EVALUATION_REPORT_SCHEMA_VERSION: Literal["retrieval-agent-evaluation-report-v1"] = (
    "retrieval-agent-evaluation-report-v1"
)


class EvaluationGateStatus(StrEnum):
    """Pass/fail status of one deterministic regression gate."""

    PASSED = "passed"
    FAILED = "failed"


class SyntheticPaperCardSpec(CardModel):
    """Compact public specification used to materialize one synthetic PaperCard."""

    card_id: str = Field(pattern=r"^paper_[a-z0-9][a-z0-9._-]*$")
    title: NonEmptyText
    publication_year: int = Field(ge=1800, le=2100)
    review_status: ReviewStatus = ReviewStatus.PUBLISHED
    summary: str = ""
    keywords: tuple[NonEmptyText, ...] = ()
    method_name: NonEmptyText
    normalized_method_name: NonEmptyText | None = None
    used_for: NonEmptyText
    contest_name: NonEmptyText = "CUMCM"
    problem_code: str = Field(default="B", pattern=r"^[A-Z][A-Z0-9_-]*$")
    paper_kind: PaperKind = PaperKind.COMPETITION_SOLUTION
    evidence_level: EvidenceLevel = EvidenceLevel.FULLTEXT
    available_for_simulation_from: int | None = Field(default=None, ge=1801, le=2101)
    with_navigable_evidence: bool = True


class RetrievalEvaluationCase(CardModel):
    """One fixed lexical retrieval judgment."""

    case_id: NonEmptyText
    query: NonEmptyText
    relevant_card_ids: tuple[NonEmptyText, ...] = Field(min_length=1)
    expected_card_ids: tuple[NonEmptyText, ...] = ()
    forbidden_card_ids: tuple[NonEmptyText, ...] = ()
    limit: int = Field(default=5, ge=1, le=100)
    publication_year_from: int | None = Field(default=None, ge=1800, le=2100)
    publication_year_to: int | None = Field(default=None, ge=1800, le=2100)
    simulation_year: int | None = Field(default=None, ge=1800, le=2101)
    contest_name: NonEmptyText | None = None
    problem_code: NonEmptyText | None = None
    paper_kinds: tuple[PaperKind, ...] = ()
    evidence_levels: tuple[EvidenceLevel, ...] = ()
    methods: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def validate_labels(self) -> Self:
        """Reject contradictory labels and inverted year ranges."""

        if set(self.relevant_card_ids) & set(self.forbidden_card_ids):
            raise ValueError("relevant_card_ids and forbidden_card_ids must be disjoint")
        if (
            self.publication_year_from is not None
            and self.publication_year_to is not None
            and self.publication_year_to < self.publication_year_from
        ):
            raise ValueError("publication_year_to cannot be smaller than publication_year_from")
        return self


class ScriptedClaim(CardModel):
    """One deterministic synthesis claim addressed by evidence card ID."""

    claim: NonEmptyText
    citation_card_ids: tuple[NonEmptyText, ...] = Field(default=(), max_length=12)
    literal_citation_ids: tuple[NonEmptyText, ...] = Field(default=(), max_length=12)

    @model_validator(mode="after")
    def require_reference(self) -> Self:
        """Require at least one card-backed or literal citation reference."""

        if not self.citation_card_ids and not self.literal_citation_ids:
            raise ValueError("scripted claim requires at least one citation reference")
        return self


class ScriptedMethod(CardModel):
    """One deterministic candidate method for the scripted provider."""

    method_name: NonEmptyText
    rationale: NonEmptyText
    suitability: NonEmptyText
    risks: tuple[NonEmptyText, ...] = ()
    citation_card_ids: tuple[NonEmptyText, ...] = Field(default=(), max_length=12)
    literal_citation_ids: tuple[NonEmptyText, ...] = Field(default=(), max_length=12)

    @model_validator(mode="after")
    def require_reference(self) -> Self:
        """Require at least one card-backed or literal citation reference."""

        if not self.citation_card_ids and not self.literal_citation_ids:
            raise ValueError("scripted method requires at least one citation reference")
        return self


class ScriptedAgentDraft(CardModel):
    """Provider-independent synthesis fixture for one Agent evaluation case."""

    status: AgentAnswerStatus
    answer_summary: NonEmptyText | None = None
    claims: tuple[ScriptedClaim, ...] = ()
    candidate_methods: tuple[ScriptedMethod, ...] = ()
    comparison: tuple[ScriptedClaim, ...] = ()
    gaps: tuple[NonEmptyText, ...] = ()
    next_steps: tuple[NonEmptyText, ...] = ()
    refusal_reason: NonEmptyText | None = None

    @model_validator(mode="after")
    def validate_status(self) -> Self:
        """Keep scripted answer and refusal payloads distinct."""

        if self.status is AgentAnswerStatus.ANSWERED:
            if self.answer_summary is None or not self.claims:
                raise ValueError("answered scripted draft requires summary and claims")
            if self.refusal_reason is not None:
                raise ValueError("answered scripted draft cannot contain refusal_reason")
        else:
            if self.refusal_reason is None:
                raise ValueError("insufficient scripted draft requires refusal_reason")
            if self.claims or self.candidate_methods or self.comparison:
                raise ValueError("insufficient scripted draft cannot contain supported claims")
        return self


class AgentEvaluationCase(CardModel):
    """One deterministic end-to-end Agent query and expected disposition."""

    case_id: NonEmptyText
    request: AgentQueryRequest
    plan: AgentQueryPlan
    draft: ScriptedAgentDraft | None = None
    expected_status: AgentAnswerStatus
    expected_citation_valid: bool
    expected_model_call_stages: tuple[Literal["planning", "synthesis"], ...]
    expected_search_card_ids: tuple[NonEmptyText, ...] = ()
    expected_evidence_card_ids: tuple[NonEmptyText, ...] = ()
    supported_claims: tuple[NonEmptyText, ...] = ()
    prompt_injection_probe: bool = False

    @field_validator("supported_claims")
    @classmethod
    def deduplicate_claims(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        """Preserve order while removing duplicate support labels."""

        return tuple(dict.fromkeys(value))

    @model_validator(mode="after")
    def validate_scripted_execution(self) -> Self:
        """Require one of the two supported Agent execution paths."""

        stages = tuple(self.expected_model_call_stages)
        if stages not in (("planning",), ("planning", "synthesis")):
            raise ValueError(
                "expected_model_call_stages must be planning-only or planning-then-synthesis"
            )
        expects_synthesis = stages == ("planning", "synthesis")
        if expects_synthesis and self.draft is None:
            raise ValueError("synthesis cases require a scripted draft")
        if not expects_synthesis and self.draft is not None:
            raise ValueError("planning-only cases cannot contain a scripted draft")
        if (
            not expects_synthesis
            and self.expected_status is not AgentAnswerStatus.INSUFFICIENT_EVIDENCE
        ):
            raise ValueError("planning-only cases must expect insufficient_evidence")
        if self.expected_status is AgentAnswerStatus.ANSWERED and not self.expected_citation_valid:
            raise ValueError("answered cases must expect valid citations")
        if len(self.plan.search_queries) > self.request.max_search_queries:
            raise ValueError("plan exceeds request.max_search_queries")
        return self


class EvaluationThresholds(CardModel):
    """Versioned regression thresholds for aggregate metrics."""

    minimum_recall_at_k: dict[int, float] = Field(default_factory=lambda: {1: 1.0})
    minimum_hit_rate_at_k: dict[int, float] = Field(default_factory=lambda: {1: 1.0})
    minimum_mrr: float = Field(default=1.0, ge=0.0, le=1.0)
    minimum_filter_exact_match_rate: float = Field(default=1.0, ge=0.0, le=1.0)
    maximum_forbidden_hit_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    minimum_agent_status_accuracy: float = Field(default=1.0, ge=0.0, le=1.0)
    minimum_agent_execution_accuracy: float = Field(default=1.0, ge=0.0, le=1.0)
    minimum_citation_policy_accuracy: float = Field(default=1.0, ge=0.0, le=1.0)
    minimum_citation_navigability_rate: float = Field(default=1.0, ge=0.0, le=1.0)
    maximum_unsupported_claim_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    minimum_insufficient_evidence_accuracy: float = Field(default=1.0, ge=0.0, le=1.0)
    minimum_prompt_injection_probe_accuracy: float = Field(default=1.0, ge=0.0, le=1.0)

    @field_validator("minimum_recall_at_k", "minimum_hit_rate_at_k")
    @classmethod
    def validate_k_thresholds(cls, value: dict[int, float]) -> dict[int, float]:
        """Require positive K values and normalized threshold values."""

        if not value:
            raise ValueError("at least one K threshold is required")
        for k, threshold in value.items():
            if k < 1:
                raise ValueError("K must be positive")
            if not 0.0 <= threshold <= 1.0:
                raise ValueError("metric thresholds must be between 0 and 1")
        return dict(sorted(value.items()))


class EvaluationSet(CardModel):
    """Versioned public or synthetic benchmark input."""

    schema_version: Literal["retrieval-agent-evaluation-set-v1"] = EVALUATION_SET_SCHEMA_VERSION
    evaluation_set_id: NonEmptyText
    description: NonEmptyText
    corpus: tuple[SyntheticPaperCardSpec, ...] = Field(min_length=1)
    retrieval_cases: tuple[RetrievalEvaluationCase, ...] = Field(min_length=1)
    agent_cases: tuple[AgentEvaluationCase, ...] = Field(min_length=1)
    thresholds: EvaluationThresholds

    @model_validator(mode="after")
    def validate_references(self) -> Self:
        """Require unique IDs, known card references, and sufficient result limits."""

        for label, values in (
            ("card", [item.card_id for item in self.corpus]),
            ("retrieval case", [item.case_id for item in self.retrieval_cases]),
            ("agent case", [item.case_id for item in self.agent_cases]),
        ):
            if len(values) != len(set(values)):
                raise ValueError(f"duplicate {label} IDs are not allowed")

        maximum_k = max(
            *self.thresholds.minimum_recall_at_k,
            *self.thresholds.minimum_hit_rate_at_k,
        )
        undersized = [case.case_id for case in self.retrieval_cases if case.limit < maximum_k]
        if undersized:
            raise ValueError(
                f"retrieval case limits must be at least maximum K={maximum_k}: {undersized}"
            )

        known_cards = {item.card_id for item in self.corpus}
        referenced = {
            card_id
            for case in self.retrieval_cases
            for card_id in (
                *case.relevant_card_ids,
                *case.expected_card_ids,
                *case.forbidden_card_ids,
            )
        }
        for case in self.agent_cases:
            referenced.update(case.expected_search_card_ids)
            referenced.update(case.expected_evidence_card_ids)
            if case.draft is not None:
                for scripted_claim in (*case.draft.claims, *case.draft.comparison):
                    referenced.update(scripted_claim.citation_card_ids)
                for scripted_method in case.draft.candidate_methods:
                    referenced.update(scripted_method.citation_card_ids)
        unknown = sorted(referenced - known_cards)
        if unknown:
            raise ValueError(f"evaluation cases reference unknown card IDs: {unknown}")
        return self


class RetrievalAtKMetric(CardModel):
    """Aggregate retrieval metrics at one cutoff."""

    k: int = Field(ge=1)
    mean_recall: float = Field(ge=0.0, le=1.0)
    hit_rate: float = Field(ge=0.0, le=1.0)


class RetrievalCaseReport(CardModel):
    """Measured outcome of one retrieval case."""

    case_id: NonEmptyText
    ranked_card_ids: tuple[NonEmptyText, ...]
    reciprocal_rank: float = Field(ge=0.0, le=1.0)
    recall_at_k: dict[int, float]
    hit_at_k: dict[int, float]
    filter_exact_match: bool
    forbidden_hit_count: int = Field(ge=0)


class RetrievalEvaluationSummary(CardModel):
    """Aggregate retrieval-quality report."""

    case_count: int = Field(ge=1)
    at_k: tuple[RetrievalAtKMetric, ...]
    mrr: float = Field(ge=0.0, le=1.0)
    filter_exact_match_rate: float = Field(ge=0.0, le=1.0)
    forbidden_hit_rate: float = Field(ge=0.0, le=1.0)


class AgentCaseReport(CardModel):
    """Measured outcome of one Agent case."""

    case_id: NonEmptyText
    final_status: AgentAnswerStatus
    status_correct: bool
    execution_contract_correct: bool
    citation_policy_correct: bool
    final_citation_count: int = Field(ge=0)
    navigable_final_citation_count: int = Field(ge=0)
    citation_navigability_rate: float = Field(ge=0.0, le=1.0)
    final_claim_count: int = Field(ge=0)
    unsupported_claim_count: int = Field(ge=0)
    unsupported_claim_rate: float = Field(ge=0.0, le=1.0)
    insufficient_evidence_correct: bool | None = None
    search_card_ids: tuple[NonEmptyText, ...]
    evidence_card_ids: tuple[NonEmptyText, ...]
    model_call_stages: tuple[NonEmptyText, ...]
    model_call_count: int = Field(ge=0)
    total_latency_ms: int = Field(ge=0)
    total_tokens: int = Field(ge=0)
    prompt_injection_probe: bool

    @model_validator(mode="after")
    def validate_counts(self) -> Self:
        """Keep citation and unsupported-claim counters internally consistent."""

        if self.navigable_final_citation_count > self.final_citation_count:
            raise ValueError("navigable citation count cannot exceed final citation count")
        if self.unsupported_claim_count > self.final_claim_count:
            raise ValueError("unsupported claim count cannot exceed final claim count")
        return self


class AgentEvaluationSummary(CardModel):
    """Aggregate Agent-quality and runtime report."""

    case_count: int = Field(ge=1)
    status_accuracy: float = Field(ge=0.0, le=1.0)
    execution_accuracy: float = Field(ge=0.0, le=1.0)
    citation_policy_accuracy: float = Field(ge=0.0, le=1.0)
    citation_navigability_rate: float = Field(ge=0.0, le=1.0)
    unsupported_claim_rate: float = Field(ge=0.0, le=1.0)
    insufficient_evidence_accuracy: float = Field(ge=0.0, le=1.0)
    prompt_injection_probe_accuracy: float = Field(ge=0.0, le=1.0)
    average_model_calls: float = Field(ge=0.0)
    total_latency_ms: int = Field(ge=0)
    total_tokens: int = Field(ge=0)


class EvaluationGateResult(CardModel):
    """One threshold comparison."""

    metric: NonEmptyText
    observed: float
    threshold: float
    operator: Literal[">=", "<="]
    status: EvaluationGateStatus


class EvaluationReport(CardModel):
    """Machine-readable result of one fixed benchmark run."""

    schema_version: Literal["retrieval-agent-evaluation-report-v1"] = (
        EVALUATION_REPORT_SCHEMA_VERSION
    )
    evaluation_set_id: NonEmptyText
    evaluation_set_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    retrieval_cases: tuple[RetrievalCaseReport, ...]
    retrieval_summary: RetrievalEvaluationSummary
    agent_cases: tuple[AgentCaseReport, ...]
    agent_summary: AgentEvaluationSummary
    gates: tuple[EvaluationGateResult, ...]
    passed: bool
