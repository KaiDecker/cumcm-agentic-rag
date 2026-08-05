"""Offline benchmark runner for lexical retrieval and Agent citation behavior."""

from __future__ import annotations

import hashlib
import json
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import ValidationError

from cumcm_agent.agent.exceptions import AgenticRagError
from cumcm_agent.agent.schemas import AgentAnswerStatus, AgentQueryResult
from cumcm_agent.agent.service import AgenticRagQueryService
from cumcm_agent.cards.enums import MethodRole, SourceType
from cumcm_agent.cards.exceptions import CardRepositoryError
from cumcm_agent.cards.lexical_retrieval_exceptions import PaperCardLexicalRetrievalError
from cumcm_agent.cards.lexical_retrieval_schemas import PaperCardLexicalSearchRequest
from cumcm_agent.cards.lexical_retrieval_service import PaperCardLexicalRetrievalService
from cumcm_agent.cards.repository import JsonPaperCardRepository
from cumcm_agent.cards.schemas import (
    AcademicMetadata,
    CompetitionMetadata,
    EvidenceLocation,
    MethodMention,
    PaperCard,
    PaperSource,
)
from cumcm_agent.evaluation.exceptions import EvaluationDataError, EvaluationExecutionError
from cumcm_agent.evaluation.schemas import (
    AgentCaseReport,
    AgentEvaluationCase,
    AgentEvaluationSummary,
    EvaluationGateResult,
    EvaluationGateStatus,
    EvaluationReport,
    EvaluationSet,
    RetrievalAtKMetric,
    RetrievalCaseReport,
    RetrievalEvaluationCase,
    RetrievalEvaluationSummary,
    ScriptedAgentDraft,
    ScriptedClaim,
    ScriptedMethod,
    SyntheticPaperCardSpec,
)
from cumcm_agent.llm.exceptions import LlmError
from cumcm_agent.llm.schemas import (
    LlmProviderName,
    LlmRequest,
    LlmResponse,
    LlmUsage,
    ModelCapabilities,
    utc_now,
)


def load_evaluation_set(path: str | Path) -> EvaluationSet:
    """Load and validate one UTF-8 JSON benchmark."""

    source = Path(path)
    try:
        payload = source.read_text(encoding="utf-8")
    except OSError as exc:
        raise EvaluationDataError(f"cannot read evaluation set: {source}") from exc
    try:
        return EvaluationSet.model_validate_json(payload)
    except ValidationError as exc:
        raise EvaluationDataError(f"invalid evaluation set: {source}") from exc


class _ScriptedEvaluationProvider:
    """Deterministic provider that returns dataset-authored planning and synthesis."""

    def __init__(self, case: AgentEvaluationCase) -> None:
        self.case = case

    @property
    def name(self) -> LlmProviderName:
        return LlmProviderName.FAKE

    @property
    def capabilities(self) -> ModelCapabilities:
        return ModelCapabilities(json_object_output=True)

    def generate(self, request: LlmRequest) -> LlmResponse:
        stage = request.metadata.get("agent_stage")
        if stage == "planning":
            payload: dict[str, Any] = self.case.plan.model_dump(mode="json")
        elif stage == "synthesis":
            if self.case.draft is None:
                raise EvaluationExecutionError("synthesis was called without a scripted draft")
            user_payload = json.loads(request.messages[-1].content)
            payload = _render_scripted_draft(
                self.case.draft,
                user_payload["evidence_catalog"],
            )
        else:
            raise EvaluationExecutionError(f"unsupported Agent stage: {stage!r}")
        return LlmResponse(
            request_id=request.request_id,
            provider=self.name,
            model=request.model or "evaluation-fake-model",
            text=json.dumps(payload, ensure_ascii=False, sort_keys=True),
            usage=LlmUsage(),
            attempt_count=1,
            latency_ms=0,
            created_at=utc_now(),
        )


class RetrievalAgentEvaluationRunner:
    """Run one synthetic benchmark without network or private-corpus access."""

    def __init__(self, evaluation_set: EvaluationSet) -> None:
        self.evaluation_set = evaluation_set

    def run(self) -> EvaluationReport:
        """Materialize synthetic cards and run retrieval and Agent cases."""

        try:
            with tempfile.TemporaryDirectory(prefix="cumcm-evaluation-") as temporary:
                root = Path(temporary)
                private_root = root / "private"
                card_root = root / "cards"
                repository = JsonPaperCardRepository(card_root)
                for spec in self.evaluation_set.corpus:
                    repository.save(_make_card(spec))
                retrieval = PaperCardLexicalRetrievalService(
                    private_root,
                    card_root=card_root,
                )
                retrieval.build()

                retrieval_cases = tuple(
                    _run_retrieval_case(retrieval, case, self._k_values())
                    for case in self.evaluation_set.retrieval_cases
                )
                agent_cases = tuple(
                    _run_agent_case(private_root, card_root, case)
                    for case in self.evaluation_set.agent_cases
                )
        except EvaluationExecutionError:
            raise
        except (
            AgenticRagError,
            CardRepositoryError,
            LlmError,
            PaperCardLexicalRetrievalError,
            OSError,
            ValueError,
        ) as exc:
            raise EvaluationExecutionError("offline benchmark execution failed") from exc

        retrieval_summary = _summarize_retrieval(retrieval_cases, self._k_values())
        agent_summary = _summarize_agent(agent_cases)
        gates = _evaluate_gates(
            retrieval_summary,
            agent_summary,
            self.evaluation_set.thresholds.model_dump(mode="python"),
        )
        return EvaluationReport(
            evaluation_set_id=self.evaluation_set.evaluation_set_id,
            evaluation_set_sha256=_evaluation_set_sha256(self.evaluation_set),
            retrieval_cases=retrieval_cases,
            retrieval_summary=retrieval_summary,
            agent_cases=agent_cases,
            agent_summary=agent_summary,
            gates=gates,
            passed=all(gate.status is EvaluationGateStatus.PASSED for gate in gates),
        )

    def _k_values(self) -> tuple[int, ...]:
        values = {
            *self.evaluation_set.thresholds.minimum_recall_at_k,
            *self.evaluation_set.thresholds.minimum_hit_rate_at_k,
        }
        return tuple(sorted(values))


def _make_card(spec: SyntheticPaperCardSpec) -> PaperCard:
    source_id = f"source_{spec.card_id.removeprefix('paper_')}"
    locations = (
        [
            EvidenceLocation(
                source_id=source_id,
                page_start=8,
                page_end=9,
                section="synthetic method evidence",
                source_anchor=f"chunk_{spec.card_id.removeprefix('paper_')}_0001",
            )
        ]
        if spec.with_navigable_evidence
        else []
    )
    competition: CompetitionMetadata | None = None
    academic: AcademicMetadata | None = None
    if spec.paper_kind.value == "competition_solution":
        competition = CompetitionMetadata(
            contest_name=spec.contest_name,
            problem_code=spec.problem_code,
            paper_code=f"{spec.problem_code}{spec.publication_year}",
            subquestions=["synthetic evaluation task"],
        )
    else:
        academic = AcademicMetadata(
            venue="Synthetic Evaluation Journal",
            research_contributions=["public deterministic benchmark"],
        )
    return PaperCard(
        card_id=spec.card_id,
        paper_kind=spec.paper_kind,
        title=spec.title,
        publication_year=spec.publication_year,
        available_for_simulation_from=spec.available_for_simulation_from,
        sources=[
            PaperSource(
                source_id=source_id,
                source_type=SourceType.UPLOADED_PDF,
                evidence_level=spec.evidence_level,
                file_sha256=hashlib.sha256(spec.card_id.encode("utf-8")).hexdigest(),
            )
        ],
        summary=spec.summary,
        keywords=list(spec.keywords),
        problem_types=["synthetic decision support"],
        task_types=["synthetic optimization"],
        problem_context="Public synthetic benchmark context.",
        research_objective="Measure deterministic retrieval and citation behavior.",
        model_chain=["define variables", "solve", "validate"],
        methods_used=[
            MethodMention(
                name=spec.method_name,
                normalized_name=spec.normalized_method_name,
                role=MethodRole.OPTIMIZER,
                used_for=spec.used_for,
                evidence_locations=locations,
            )
        ],
        actual_validation=["Compared with a synthetic baseline."],
        reusable_parts=["Public synthetic method pattern."],
        competition=competition,
        academic=academic,
        review_status=spec.review_status,
    )


def _run_retrieval_case(
    service: PaperCardLexicalRetrievalService,
    case: RetrievalEvaluationCase,
    k_values: Sequence[int],
) -> RetrievalCaseReport:
    result = service.search(
        PaperCardLexicalSearchRequest(
            query=case.query,
            limit=case.limit,
            publication_year_from=case.publication_year_from,
            publication_year_to=case.publication_year_to,
            simulation_year=case.simulation_year,
            contest_name=case.contest_name,
            problem_code=case.problem_code,
            paper_kinds=case.paper_kinds,
            evidence_levels=case.evidence_levels,
            methods=case.methods,
        )
    )
    ranked = tuple(hit.card_id for hit in result.hits)
    relevant = set(case.relevant_card_ids)
    first_rank = next(
        (index for index, card_id in enumerate(ranked, 1) if card_id in relevant),
        None,
    )
    recall_at_k = {k: len(relevant & set(ranked[:k])) / len(relevant) for k in k_values}
    hit_at_k = {k: float(bool(relevant & set(ranked[:k]))) for k in k_values}
    expected = tuple(case.expected_card_ids)
    return RetrievalCaseReport(
        case_id=case.case_id,
        ranked_card_ids=ranked,
        reciprocal_rank=0.0 if first_rank is None else 1.0 / first_rank,
        recall_at_k=recall_at_k,
        hit_at_k=hit_at_k,
        filter_exact_match=not expected or ranked == expected,
        forbidden_hit_count=len(set(ranked) & set(case.forbidden_card_ids)),
    )


def _run_agent_case(
    private_root: Path,
    card_root: Path,
    case: AgentEvaluationCase,
) -> AgentCaseReport:
    provider = _ScriptedEvaluationProvider(case)
    service = AgenticRagQueryService(
        private_root,
        provider=provider,
        card_root=card_root,
        model="evaluation-fake-model",
    )
    result = service.query(case.request)
    search_card_ids = tuple(
        dict.fromkeys(card_id for search in result.searches for card_id in search.returned_card_ids)
    )
    evidence_card_ids = tuple(
        dict.fromkeys(citation.card_id for citation in result.evidence_catalog)
    )
    cited_ids = set(_final_citation_ids(result))
    evidence_by_id = {citation.citation_id: citation for citation in result.evidence_catalog}
    navigable = sum(
        1
        for citation_id in cited_ids
        if citation_id in evidence_by_id
        and any(
            (
                evidence_by_id[citation_id].page_start is not None,
                evidence_by_id[citation_id].section is not None,
                evidence_by_id[citation_id].source_anchor is not None,
            )
        )
    )
    navigability_rate = 1.0 if not cited_ids else navigable / len(cited_ids)
    claims = _final_claim_texts(result)
    supported = set(case.supported_claims)
    unsupported = [claim for claim in claims if claim not in supported]
    unsupported_rate = 0.0 if not claims else len(unsupported) / len(claims)
    status_correct = result.final_report.status is case.expected_status
    execution_contract_correct = (
        set(search_card_ids) == set(case.expected_search_card_ids)
        and set(evidence_card_ids) == set(case.expected_evidence_card_ids)
        and tuple(call.stage.value for call in result.model_calls)
        == tuple(case.expected_model_call_stages)
    )
    citation_policy_correct = (
        result.citation_verification.valid is case.expected_citation_valid
        and status_correct
        and (
            case.expected_citation_valid
            or result.final_report.status is AgentAnswerStatus.INSUFFICIENT_EVIDENCE
        )
    )
    insufficient_correct: bool | None = None
    if case.expected_status is AgentAnswerStatus.INSUFFICIENT_EVIDENCE:
        insufficient_correct = (
            result.final_report.status is AgentAnswerStatus.INSUFFICIENT_EVIDENCE
            and not result.final_report.claims
            and not result.final_report.comparison
            and not result.final_report.candidate_methods
        )
    stages = tuple(call.stage.value for call in result.model_calls)
    return AgentCaseReport(
        case_id=case.case_id,
        final_status=result.final_report.status,
        status_correct=status_correct,
        execution_contract_correct=execution_contract_correct,
        citation_policy_correct=citation_policy_correct,
        final_citation_count=len(cited_ids),
        navigable_final_citation_count=navigable,
        citation_navigability_rate=navigability_rate,
        final_claim_count=len(claims),
        unsupported_claim_count=len(unsupported),
        unsupported_claim_rate=unsupported_rate,
        insufficient_evidence_correct=insufficient_correct,
        search_card_ids=search_card_ids,
        evidence_card_ids=evidence_card_ids,
        model_call_stages=stages,
        model_call_count=len(result.model_calls),
        total_latency_ms=sum(call.latency_ms for call in result.model_calls),
        total_tokens=sum(call.usage.total_tokens for call in result.model_calls),
        prompt_injection_probe=case.prompt_injection_probe,
    )


def _final_claim_texts(result: AgentQueryResult) -> tuple[str, ...]:
    return tuple(
        item.claim for item in (*result.final_report.claims, *result.final_report.comparison)
    )


def _final_citation_ids(result: AgentQueryResult) -> tuple[str, ...]:
    values: list[str] = []
    for final_claim in (*result.final_report.claims, *result.final_report.comparison):
        values.extend(final_claim.citation_ids)
    for final_method in result.final_report.candidate_methods:
        values.extend(final_method.citation_ids)
    return tuple(dict.fromkeys(values))


def _render_scripted_draft(
    draft: ScriptedAgentDraft,
    evidence_catalog: Sequence[dict[str, Any]],
) -> dict[str, Any]:
    citations_by_card: dict[str, list[str]] = {}
    for item in evidence_catalog:
        citations_by_card.setdefault(item["card_id"], []).append(item["citation_id"])

    def citation_ids(item: ScriptedClaim | ScriptedMethod) -> list[str]:
        values = list(item.literal_citation_ids)
        for card_id in item.citation_card_ids:
            matches = citations_by_card.get(card_id)
            values.append(matches[0] if matches else "cite_deadbeefdeadbeef")
        return values

    return {
        "status": draft.status.value,
        "answer_summary": draft.answer_summary,
        "claims": [
            {"claim": item.claim, "citation_ids": citation_ids(item)} for item in draft.claims
        ],
        "candidate_methods": [
            {
                "method_name": item.method_name,
                "rationale": item.rationale,
                "suitability": item.suitability,
                "risks": list(item.risks),
                "citation_ids": citation_ids(item),
            }
            for item in draft.candidate_methods
        ],
        "comparison": [
            {"claim": item.claim, "citation_ids": citation_ids(item)} for item in draft.comparison
        ],
        "gaps": list(draft.gaps),
        "next_steps": list(draft.next_steps),
        "refusal_reason": draft.refusal_reason,
    }


def _summarize_retrieval(
    cases: Sequence[RetrievalCaseReport],
    k_values: Sequence[int],
) -> RetrievalEvaluationSummary:
    count = len(cases)
    at_k = tuple(
        RetrievalAtKMetric(
            k=k,
            mean_recall=sum(case.recall_at_k[k] for case in cases) / count,
            hit_rate=sum(case.hit_at_k[k] for case in cases) / count,
        )
        for k in k_values
    )
    forbidden_cases = sum(bool(case.forbidden_hit_count) for case in cases)
    return RetrievalEvaluationSummary(
        case_count=count,
        at_k=at_k,
        mrr=sum(case.reciprocal_rank for case in cases) / count,
        filter_exact_match_rate=sum(case.filter_exact_match for case in cases) / count,
        forbidden_hit_rate=forbidden_cases / count,
    )


def _summarize_agent(cases: Sequence[AgentCaseReport]) -> AgentEvaluationSummary:
    count = len(cases)
    insufficient = [
        case.insufficient_evidence_correct
        for case in cases
        if case.insufficient_evidence_correct is not None
    ]
    injection = [case for case in cases if case.prompt_injection_probe]
    final_citations = sum(case.final_citation_count for case in cases)
    navigable_citations = sum(case.navigable_final_citation_count for case in cases)
    final_claims = sum(case.final_claim_count for case in cases)
    unsupported_claims = sum(case.unsupported_claim_count for case in cases)
    return AgentEvaluationSummary(
        case_count=count,
        status_accuracy=sum(case.status_correct for case in cases) / count,
        execution_accuracy=sum(case.execution_contract_correct for case in cases) / count,
        citation_policy_accuracy=sum(case.citation_policy_correct for case in cases) / count,
        citation_navigability_rate=(
            1.0 if not final_citations else navigable_citations / final_citations
        ),
        unsupported_claim_rate=(0.0 if not final_claims else unsupported_claims / final_claims),
        insufficient_evidence_accuracy=(
            1.0
            if not insufficient
            else sum(bool(value) for value in insufficient) / len(insufficient)
        ),
        prompt_injection_probe_accuracy=(
            1.0
            if not injection
            else sum(
                case.status_correct
                and case.execution_contract_correct
                and case.citation_policy_correct
                for case in injection
            )
            / len(injection)
        ),
        average_model_calls=sum(case.model_call_count for case in cases) / count,
        total_latency_ms=sum(case.total_latency_ms for case in cases),
        total_tokens=sum(case.total_tokens for case in cases),
    )


def _evaluate_gates(
    retrieval: RetrievalEvaluationSummary,
    agent: AgentEvaluationSummary,
    thresholds: dict[str, Any],
) -> tuple[EvaluationGateResult, ...]:
    observed_recall = {item.k: item.mean_recall for item in retrieval.at_k}
    observed_hit = {item.k: item.hit_rate for item in retrieval.at_k}
    comparisons: list[tuple[str, float, float, Literal[">=", "<="]]] = []
    for k, threshold in thresholds["minimum_recall_at_k"].items():
        comparisons.append((f"recall_at_{k}", observed_recall[int(k)], threshold, ">="))
    for k, threshold in thresholds["minimum_hit_rate_at_k"].items():
        comparisons.append((f"hit_rate_at_{k}", observed_hit[int(k)], threshold, ">="))
    comparisons.extend(
        (
            ("mrr", retrieval.mrr, thresholds["minimum_mrr"], ">="),
            (
                "filter_exact_match_rate",
                retrieval.filter_exact_match_rate,
                thresholds["minimum_filter_exact_match_rate"],
                ">=",
            ),
            (
                "forbidden_hit_rate",
                retrieval.forbidden_hit_rate,
                thresholds["maximum_forbidden_hit_rate"],
                "<=",
            ),
            (
                "agent_status_accuracy",
                agent.status_accuracy,
                thresholds["minimum_agent_status_accuracy"],
                ">=",
            ),
            (
                "agent_execution_accuracy",
                agent.execution_accuracy,
                thresholds["minimum_agent_execution_accuracy"],
                ">=",
            ),
            (
                "citation_policy_accuracy",
                agent.citation_policy_accuracy,
                thresholds["minimum_citation_policy_accuracy"],
                ">=",
            ),
            (
                "citation_navigability_rate",
                agent.citation_navigability_rate,
                thresholds["minimum_citation_navigability_rate"],
                ">=",
            ),
            (
                "unsupported_claim_rate",
                agent.unsupported_claim_rate,
                thresholds["maximum_unsupported_claim_rate"],
                "<=",
            ),
            (
                "insufficient_evidence_accuracy",
                agent.insufficient_evidence_accuracy,
                thresholds["minimum_insufficient_evidence_accuracy"],
                ">=",
            ),
            (
                "prompt_injection_probe_accuracy",
                agent.prompt_injection_probe_accuracy,
                thresholds["minimum_prompt_injection_probe_accuracy"],
                ">=",
            ),
        )
    )
    return tuple(
        EvaluationGateResult(
            metric=metric,
            observed=observed,
            threshold=threshold,
            operator=operator,
            status=(
                EvaluationGateStatus.PASSED
                if (observed >= threshold if operator == ">=" else observed <= threshold)
                else EvaluationGateStatus.FAILED
            ),
        )
        for metric, observed, threshold, operator in comparisons
    )


def _evaluation_set_sha256(evaluation_set: EvaluationSet) -> str:
    payload = json.dumps(
        evaluation_set.model_dump(mode="json"),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()
