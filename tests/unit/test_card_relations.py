"""Tests for paper-to-method relationships."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from cumcm_agent.cards import EvidenceLocation, MethodRole, PaperMethodLink


def test_paper_method_link_serializes() -> None:
    link = PaperMethodLink(
        link_id="link_2018_b217_monte_carlo",
        paper_card_id="paper_2018_b217",
        method_id="method_monte_carlo",
        mention_id="mention_monte_carlo",
        role=MethodRole.UNCERTAINTY_ANALYSIS,
        used_for="分析设备随机故障下的稳健性",
        evidence_locations=[
            EvidenceLocation(
                page_start=20,
                page_end=22,
                section="蒙特卡洛模拟",
            )
        ],
        confidence=0.95,
    )

    payload = link.model_dump(mode="json")

    assert payload["paper_card_id"] == "paper_2018_b217"
    assert payload["method_id"] == "method_monte_carlo"
    assert payload["role"] == "uncertainty_analysis"
    assert payload["confidence"] == 0.95


@pytest.mark.parametrize("confidence", [-0.01, 1.01])
def test_paper_method_link_rejects_invalid_confidence(confidence: float) -> None:
    with pytest.raises(ValidationError):
        PaperMethodLink(
            paper_card_id="paper_2018_b217",
            method_id="method_monte_carlo",
            role=MethodRole.UNCERTAINTY_ANALYSIS,
            used_for="稳健性分析",
            confidence=confidence,
        )


def test_paper_method_link_rejects_invalid_identifiers() -> None:
    with pytest.raises(ValidationError):
        PaperMethodLink(
            paper_card_id="2018_B217",
            method_id="monte_carlo",
            role=MethodRole.UNCERTAINTY_ANALYSIS,
            used_for="稳健性分析",
        )
