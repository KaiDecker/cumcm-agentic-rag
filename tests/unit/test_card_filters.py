"""Tests for repository-level paper-card filters."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from cumcm_agent.cards import (
    AcademicMetadata,
    CardQuery,
    CompetitionMetadata,
    EvidenceLevel,
    PaperCard,
    PaperKind,
    PaperSource,
    ReviewStatus,
    SourceType,
)


def make_card(
    *,
    card_id: str = "paper_2018_b217",
    year: int = 2018,
    paper_kind: PaperKind = PaperKind.COMPETITION_SOLUTION,
    review_status: ReviewStatus = ReviewStatus.PUBLISHED,
    contest_name: str = "CUMCM",
    problem_code: str = "B",
) -> PaperCard:
    common: dict[str, object] = {
        "card_id": card_id,
        "paper_kind": paper_kind,
        "title": f"Example {card_id}",
        "publication_year": year,
        "sources": [
            PaperSource(
                source_type=SourceType.MANUAL,
                evidence_level=EvidenceLevel.FULLTEXT,
            )
        ],
        "review_status": review_status,
    }

    if paper_kind is PaperKind.COMPETITION_SOLUTION:
        common["competition"] = CompetitionMetadata(
            contest_name=contest_name,
            problem_code=problem_code,
            paper_code="B217",
        )
    else:
        common["academic"] = AcademicMetadata(venue="Example Journal")

    return PaperCard.model_validate(common)


def test_query_filters_by_kind_year_and_status() -> None:
    query = CardQuery(
        paper_kinds={PaperKind.COMPETITION_SOLUTION},
        review_statuses={ReviewStatus.PUBLISHED},
        publication_year_from=2018,
        publication_year_to=2020,
    )

    assert query.matches(make_card()) is True
    assert query.matches(make_card(year=2017)) is False
    assert query.matches(make_card(review_status=ReviewStatus.DRAFT)) is False
    assert (
        query.matches(
            make_card(
                card_id="paper_academic",
                paper_kind=PaperKind.ACADEMIC_RESEARCH,
            )
        )
        is False
    )


def test_query_filters_by_evidence_level() -> None:
    card = make_card()

    assert CardQuery(evidence_levels={EvidenceLevel.FULLTEXT}).matches(card) is True
    assert CardQuery(evidence_levels={EvidenceLevel.ABSTRACT_ONLY}).matches(card) is False


def test_query_enforces_historical_simulation_cutoff() -> None:
    card = make_card(year=2018)

    assert CardQuery(simulation_year=2018).matches(card) is False
    assert CardQuery(simulation_year=2019).matches(card) is True


def test_query_filters_competition_metadata() -> None:
    card = make_card(contest_name="CUMCM", problem_code="B")

    assert CardQuery(contest_name="cumcm", problem_code="b").matches(card) is True
    assert CardQuery(contest_name="MCM").matches(card) is False


def test_query_can_exclude_archived_cards() -> None:
    archived = make_card(review_status=ReviewStatus.ARCHIVED)

    assert CardQuery().matches(archived) is True
    assert CardQuery(include_archived=False).matches(archived) is False


def test_query_rejects_inverted_year_range() -> None:
    with pytest.raises(ValidationError, match="publication_year_to cannot be smaller"):
        CardQuery(publication_year_from=2020, publication_year_to=2019)
