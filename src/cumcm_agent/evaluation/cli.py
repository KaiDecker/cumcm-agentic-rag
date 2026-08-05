"""Run the fixed offline retrieval and Agent regression benchmark."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from cumcm_agent.evaluation.exceptions import EvaluationError
from cumcm_agent.evaluation.runner import RetrievalAgentEvaluationRunner, load_evaluation_set


def build_parser() -> argparse.ArgumentParser:
    """Build the PR25 evaluation command-line interface."""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset",
        default="evaluation/benchmarks/synthetic-v1.json",
        help="Versioned UTF-8 evaluation-set JSON.",
    )
    parser.add_argument("--output", help="Optional UTF-8 JSON report path.")
    parser.add_argument("--json", action="store_true", help="Print the full JSON report.")
    parser.add_argument(
        "--allow-regression",
        action="store_true",
        help="Return success even when a threshold fails.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the benchmark and return a regression-sensitive exit code."""

    args = build_parser().parse_args(argv)
    try:
        evaluation_set = load_evaluation_set(args.dataset)
        report = RetrievalAgentEvaluationRunner(evaluation_set).run()
    except (EvaluationError, OSError, ValueError) as exc:
        print(f"ERROR: {exc}")
        return 1
    serialized = report.model_dump_json(indent=2)

    if args.output:
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(serialized + "\n", encoding="utf-8")

    if args.json:
        print(serialized)
    else:
        print(f"Evaluation set: {report.evaluation_set_id}")
        print(f"Passed: {str(report.passed).lower()}")
        print(f"Retrieval cases: {report.retrieval_summary.case_count}")
        print(f"MRR: {report.retrieval_summary.mrr:.6f}")
        for item in report.retrieval_summary.at_k:
            print(f"Recall@{item.k}: {item.mean_recall:.6f} Hit@{item.k}: {item.hit_rate:.6f}")
        print(f"Agent cases: {report.agent_summary.case_count}")
        print(f"Agent status accuracy: {report.agent_summary.status_accuracy:.6f}")
        print(f"Citation policy accuracy: {report.agent_summary.citation_policy_accuracy:.6f}")
        print(f"Unsupported claim rate: {report.agent_summary.unsupported_claim_rate:.6f}")
        for gate in report.gates:
            print(
                f"{gate.status.value}: {gate.metric} "
                f"{gate.observed:.6f} {gate.operator} {gate.threshold:.6f}"
            )

    return 0 if report.passed or args.allow_regression else 1


if __name__ == "__main__":
    raise SystemExit(main())
