"""Tests for paper-card domain schemas."""

from __future__ import annotations

from datetime import datetime

import pytest
from pydantic import ValidationError

from cumcm_agent.cards import (
    AcademicMetadata,
    CompetitionMetadata,
    EvidenceLevel,
    EvidenceLocation,
    MethodMention,
    MethodRole,
    PaperCard,
    PaperKind,
    PaperSource,
    SourceType,
)


def make_pdf_source() -> PaperSource:
    return PaperSource(
        source_id="source_2018_b217_pdf",
        source_type=SourceType.UPLOADED_PDF,
        evidence_level=EvidenceLevel.FULLTEXT,
        local_document_id="document_2018_b217",
        file_sha256="A" * 64,
    )


def make_competition_card(**overrides: object) -> PaperCard:
    values: dict[str, object] = {
        "card_id": "paper_2018_b217",
        "paper_kind": PaperKind.COMPETITION_SOLUTION,
        "title": "基于多原则比较和蒙特卡洛模拟的RGV动态调度模型",
        "publication_year": 2018,
        "sources": [make_pdf_source()],
        "summary": "研究多设备环境下的动态调度和随机故障问题。",
        "problem_types": ["动态调度"],
        "model_chain": ["离散事件仿真", "调度规则比较", "蒙特卡洛分析"],
        "methods_used": [
            MethodMention(
                mention_id="mention_monte_carlo",
                name="蒙特卡洛模拟",
                role=MethodRole.UNCERTAINTY_ANALYSIS,
                used_for="分析随机故障下的策略稳定性",
            )
        ],
        "actual_validation": ["多次随机实验"],
        "reusable_parts": ["统一仿真器比较多种调度规则"],
        "competition": CompetitionMetadata(
            contest_name="CUMCM",
            problem_code="B",
            paper_code="B217",
            subquestions=["问题一", "问题二"],
        ),
    }
    values.update(overrides)
    return PaperCard.model_validate(values)


def test_competition_card_sets_strict_historical_cutoff() -> None:
    card = make_competition_card()

    assert card.available_for_simulation_from == 2019
    assert card.is_available_for_simulation(2018) is False
    assert card.is_available_for_simulation(2019) is True


def test_card_rejects_same_year_historical_availability() -> None:
    with pytest.raises(ValidationError, match=r"publication_year \+ 1"):
        make_competition_card(available_for_simulation_from=2018)


def test_competition_card_requires_competition_metadata() -> None:
    with pytest.raises(ValidationError, match="require competition metadata"):
        make_competition_card(competition=None)


def test_academic_card_requires_academic_metadata() -> None:
    with pytest.raises(ValidationError, match="require academic metadata"):
        PaperCard(
            card_id="paper_example_academic",
            paper_kind=PaperKind.ACADEMIC_RESEARCH,
            title="Example academic paper",
            publication_year=2024,
            sources=[
                PaperSource(
                    source_type=SourceType.DOI,
                    evidence_level=EvidenceLevel.ABSTRACT_ONLY,
                    doi="10.1000/example",
                )
            ],
        )


def test_academic_card_accepts_academic_metadata() -> None:
    card = PaperCard(
        card_id="paper_example_academic",
        paper_kind=PaperKind.ACADEMIC_RESEARCH,
        title="Example academic paper",
        publication_year=2024,
        sources=[
            PaperSource(
                source_type=SourceType.DOI,
                evidence_level=EvidenceLevel.ABSTRACT_ONLY,
                doi="https://doi.org/10.1000/EXAMPLE",
            )
        ],
        academic=AcademicMetadata(
            venue="Journal of Example Research",
            research_contributions=["提出新的优化方法"],
        ),
    )

    assert card.sources[0].doi == "10.1000/example"
    assert card.available_for_simulation_from == 2025


def test_uploaded_pdf_source_normalizes_sha256() -> None:
    source = make_pdf_source()

    assert source.file_sha256 == "a" * 64


def test_web_source_requires_url() -> None:
    with pytest.raises(ValidationError, match="require source_url"):
        PaperSource(
            source_type=SourceType.WEB_PAGE,
            evidence_level=EvidenceLevel.PARTIAL_TEXT,
        )


def test_evidence_location_validates_page_range() -> None:
    with pytest.raises(ValidationError, match="page_end cannot be smaller"):
        EvidenceLocation(page_start=10, page_end=8)


def test_method_mention_populates_normalized_name() -> None:
    mention = MethodMention(
        mention_id="mention_random_forest",
        name="Random Forest",
        role=MethodRole.CORE_MODEL,
        used_for="分类预测",
    )

    assert mention.normalized_name == "random forest"


def test_card_json_round_trip() -> None:
    card = make_competition_card()
    restored = PaperCard.model_validate_json(card.model_dump_json())

    assert restored == card
    assert isinstance(restored.created_at, datetime)


def test_publishable_card_has_no_publication_issues() -> None:
    card = make_competition_card()

    assert card.publication_issues() == ()
    assert card.is_publishable is True


def test_incomplete_draft_reports_publication_issues() -> None:
    card = make_competition_card(
        summary="",
        problem_types=[],
        model_chain=[],
        methods_used=[],
        actual_validation=[],
        reusable_parts=[],
    )

    assert card.is_publishable is False
    assert "summary is missing" in card.publication_issues()
    assert "methods_used are missing" in card.publication_issues()


def test_card_rejects_unknown_fields() -> None:
    values = make_competition_card().model_dump()
    values["unexpected_field"] = "not allowed"

    with pytest.raises(ValidationError, match="Extra inputs"):
        PaperCard.model_validate(values)
