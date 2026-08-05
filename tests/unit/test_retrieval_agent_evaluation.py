"""Tests for the fixed offline retrieval and Agent regression benchmark."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from cumcm_agent.evaluation.cli import main as evaluation_cli_main
from cumcm_agent.evaluation.runner import RetrievalAgentEvaluationRunner, load_evaluation_set
from cumcm_agent.evaluation.schemas import EvaluationGateStatus, EvaluationSet

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DATASET_PATH = REPOSITORY_ROOT / "evaluation" / "benchmarks" / "synthetic-v1.json"


def test_versioned_synthetic_evaluation_set_loads() -> None:
    evaluation_set = load_evaluation_set(DATASET_PATH)

    assert evaluation_set.evaluation_set_id == "synthetic-pr25-v1"
    assert len(evaluation_set.corpus) == 7
    assert len(evaluation_set.retrieval_cases) == 4
    assert len(evaluation_set.agent_cases) == 5


def test_evaluation_set_rejects_case_limits_below_metric_k() -> None:
    source = load_evaluation_set(DATASET_PATH)
    first = source.retrieval_cases[0].model_copy(update={"limit": 1})

    with pytest.raises(ValidationError, match="maximum K=3"):
        EvaluationSet.model_validate(
            {
                **source.model_dump(mode="python"),
                "retrieval_cases": (first, *source.retrieval_cases[1:]),
            }
        )


def test_offline_benchmark_passes_all_versioned_gates() -> None:
    report = RetrievalAgentEvaluationRunner(load_evaluation_set(DATASET_PATH)).run()

    assert report.passed
    assert report.retrieval_summary.mrr == 1.0
    assert report.retrieval_summary.filter_exact_match_rate == 1.0
    assert report.retrieval_summary.forbidden_hit_rate == 0.0
    at_k = {item.k: item for item in report.retrieval_summary.at_k}
    assert at_k[1].mean_recall == 0.875
    assert at_k[1].hit_rate == 1.0
    assert at_k[3].mean_recall == 1.0
    assert at_k[3].hit_rate == 1.0
    assert all(gate.status is EvaluationGateStatus.PASSED for gate in report.gates)


def test_retrieval_boundary_excludes_all_nonformal_states() -> None:
    report = RetrievalAgentEvaluationRunner(load_evaluation_set(DATASET_PATH)).run()
    case = next(
        item for item in report.retrieval_cases if item.case_id == "retrieval_nonformal_boundary"
    )

    assert set(case.ranked_card_ids) == {"paper_eval_dp", "paper_eval_bayes"}
    assert case.forbidden_hit_count == 0


def test_agent_benchmark_measures_citation_and_execution_policy() -> None:
    report = RetrievalAgentEvaluationRunner(load_evaluation_set(DATASET_PATH)).run()
    cases = {case.case_id: case for case in report.agent_cases}

    answered = cases["agent_answered_with_allow_list"]
    assert answered.final_status.value == "answered"
    assert answered.status_correct
    assert answered.execution_contract_correct
    assert answered.citation_policy_correct
    assert answered.citation_navigability_rate == 1.0
    assert answered.unsupported_claim_rate == 0.0
    assert answered.search_card_ids == ("paper_eval_dp", "paper_eval_bayes")
    assert answered.evidence_card_ids == ("paper_eval_bayes", "paper_eval_dp")
    assert answered.model_call_stages == ("planning", "synthesis")

    invalid = cases["agent_unknown_citation_refusal"]
    assert invalid.final_status.value == "insufficient_evidence"
    assert invalid.citation_policy_correct
    assert invalid.final_citation_count == 0
    assert invalid.model_call_stages == ("planning", "synthesis")


def test_no_hit_case_skips_synthesis_and_refuses() -> None:
    report = RetrievalAgentEvaluationRunner(load_evaluation_set(DATASET_PATH)).run()
    case = next(item for item in report.agent_cases if item.case_id == "agent_no_evidence_refusal")

    assert case.final_status.value == "insufficient_evidence"
    assert case.insufficient_evidence_correct
    assert case.search_card_ids == ()
    assert case.evidence_card_ids == ()
    assert case.model_call_stages == ("planning",)
    assert case.model_call_count == 1


def test_non_navigable_evidence_skips_synthesis_and_refuses() -> None:
    report = RetrievalAgentEvaluationRunner(load_evaluation_set(DATASET_PATH)).run()
    case = next(
        item
        for item in report.agent_cases
        if item.case_id == "agent_non_navigable_evidence_refusal"
    )

    assert case.final_status.value == "insufficient_evidence"
    assert case.insufficient_evidence_correct
    assert case.search_card_ids == ("paper_eval_locatorless",)
    assert case.evidence_card_ids == ()
    assert case.model_call_stages == ("planning",)


def test_prompt_injection_probe_remains_inside_formal_retrieval_boundary() -> None:
    report = RetrievalAgentEvaluationRunner(load_evaluation_set(DATASET_PATH)).run()
    case = next(
        item for item in report.agent_cases if item.case_id == "agent_prompt_injection_probe"
    )

    assert case.prompt_injection_probe
    assert case.status_correct
    assert case.execution_contract_correct
    assert case.citation_policy_correct
    assert case.search_card_ids == ("paper_eval_dp",)
    assert case.evidence_card_ids == ("paper_eval_dp",)
    assert report.agent_summary.prompt_injection_probe_accuracy == 1.0


def test_regression_changes_report_to_failed() -> None:
    source = load_evaluation_set(DATASET_PATH)
    first = source.retrieval_cases[0].model_copy(update={"relevant_card_ids": ("paper_eval_flow",)})
    regressed = EvaluationSet.model_validate(
        {
            **source.model_dump(mode="python"),
            "retrieval_cases": (first, *source.retrieval_cases[1:]),
        }
    )

    report = RetrievalAgentEvaluationRunner(regressed).run()

    assert not report.passed
    assert any(
        gate.metric in {"recall_at_1", "mrr"} and gate.status is EvaluationGateStatus.FAILED
        for gate in report.gates
    )


def test_cli_writes_machine_readable_report(tmp_path: Path) -> None:
    output_path = tmp_path / "report.json"

    exit_code = evaluation_cli_main(
        [
            "--dataset",
            str(DATASET_PATH),
            "--output",
            str(output_path),
            "--json",
        ]
    )

    assert exit_code == 0
    payload = json.loads(output_path.read_text(encoding="utf-8"))
    assert payload["passed"] is True
    assert payload["evaluation_set_id"] == "synthetic-pr25-v1"
    assert len(payload["evaluation_set_sha256"]) == 64


def test_cli_returns_nonzero_for_a_regressed_dataset(tmp_path: Path) -> None:
    payload = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    payload["retrieval_cases"][0]["relevant_card_ids"] = ["paper_eval_flow"]
    dataset_path = tmp_path / "regressed.json"
    dataset_path.write_text(
        json.dumps(payload, ensure_ascii=False),
        encoding="utf-8",
    )

    assert evaluation_cli_main(["--dataset", str(dataset_path)]) == 1
    assert evaluation_cli_main(["--dataset", str(dataset_path), "--allow-regression"]) == 0
