"""Filtering rules for paper-card repositories."""

from __future__ import annotations

from typing import Self

from pydantic import Field, model_validator

from cumcm_agent.cards.enums import EvidenceLevel, PaperKind, ReviewStatus
from cumcm_agent.cards.schemas import CardModel, PaperCard


class CardQuery(CardModel):
    """Structured repository filters applied before retrieval ranking."""

    paper_kinds: frozenset[PaperKind] | None = None
    review_statuses: frozenset[ReviewStatus] | None = None
    evidence_levels: frozenset[EvidenceLevel] | None = None

    publication_year_from: int | None = Field(default=None, ge=1800, le=2100)
    publication_year_to: int | None = Field(default=None, ge=1800, le=2100)
    simulation_year: int | None = Field(default=None, ge=1800, le=2101)

    contest_name: str | None = None
    problem_code: str | None = None
    include_archived: bool = True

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

    def matches(self, card: PaperCard) -> bool:
        """Return whether a paper card satisfies every configured filter."""

        if self.paper_kinds is not None and card.paper_kind not in self.paper_kinds:
            return False

        if self.review_statuses is not None and card.review_status not in self.review_statuses:
            return False

        if not self.include_archived and card.review_status is ReviewStatus.ARCHIVED:
            return False

        if self.evidence_levels is not None and not any(
            source.evidence_level in self.evidence_levels for source in card.sources
        ):
            return False

        if (
            self.publication_year_from is not None
            and card.publication_year < self.publication_year_from
        ):
            return False

        if (
            self.publication_year_to is not None
            and card.publication_year > self.publication_year_to
        ):
            return False

        if self.simulation_year is not None and not card.is_available_for_simulation(
            self.simulation_year
        ):
            return False

        competition = card.competition

        if self.contest_name is not None and (
            competition is None
            or competition.contest_name.casefold() != self.contest_name.strip().casefold()
        ):
            return False

        return self.problem_code is None or (
            competition is not None
            and competition.problem_code.casefold() == self.problem_code.strip().casefold()
        )
