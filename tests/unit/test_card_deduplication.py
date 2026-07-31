# ruff: noqa: RUF001

"""Tests for paper-card duplicate detection."""

from __future__ import annotations

from cumcm_agent.cards import (
    AcademicMetadata,
    CompetitionMetadata,
    DuplicateReason,
    EvidenceLevel,
    PaperCard,
    PaperKind,
    PaperSource,
    SourceType,
    find_duplicate_cards,
    normalize_title,
    normalize_url,
)


def make_competition_card(
    *,
    card_id: str,
    title: str = "动态调度：一种方法",
    year: int = 2018,
    doi: str | None = None,
    source_url: str | None = None,
    file_sha256: str | None = None,
    paper_code: str = "B217",
) -> PaperCard:
    source_type = SourceType.MANUAL
    if doi is not None:
        source_type = SourceType.DOI
    elif source_url is not None:
        source_type = SourceType.WEB_PAGE
    elif file_sha256 is not None:
        source_type = SourceType.UPLOADED_PDF

    return PaperCard(
        card_id=card_id,
        paper_kind=PaperKind.COMPETITION_SOLUTION,
        title=title,
        publication_year=year,
        sources=[
            PaperSource(
                source_type=source_type,
                evidence_level=EvidenceLevel.FULLTEXT,
                doi=doi,
                source_url=source_url,
                file_sha256=file_sha256,
            )
        ],
        competition=CompetitionMetadata(
            contest_name="CUMCM",
            problem_code="B",
            paper_code=paper_code,
        ),
    )


def test_title_normalization_removes_spacing_and_punctuation() -> None:
    assert normalize_title("动态调度：一种方法") == normalize_title("动态 调度—一种方法")


def test_url_normalization_removes_fragment_and_sorts_query() -> None:
    first = normalize_url("HTTPS://Example.COM:443/paper/?b=2&a=1#section")
    second = normalize_url("https://example.com/paper?a=1&b=2")

    assert first == second


def test_duplicate_detection_matches_doi() -> None:
    existing = make_competition_card(
        card_id="paper_existing",
        doi="10.1000/example",
    )
    candidate = make_competition_card(
        card_id="paper_candidate",
        doi="https://doi.org/10.1000/EXAMPLE",
        paper_code="B999",
        title="Different title",
    )

    report = find_duplicate_cards(candidate, [existing])

    assert report.is_duplicate is True
    assert report.matches[0].reasons == (DuplicateReason.DOI,)


def test_duplicate_detection_groups_multiple_reasons() -> None:
    digest = "a" * 64
    existing = make_competition_card(
        card_id="paper_existing",
        source_url="https://example.com/paper?a=1&b=2",
        title="动态调度：一种方法",
    )
    existing.sources.append(
        PaperSource(
            source_type=SourceType.UPLOADED_PDF,
            evidence_level=EvidenceLevel.FULLTEXT,
            file_sha256=digest,
        )
    )
    candidate = make_competition_card(
        card_id="paper_candidate",
        source_url="https://example.com/paper/?b=2&a=1#top",
        file_sha256=None,
    )
    candidate.sources.append(
        PaperSource(
            source_type=SourceType.UPLOADED_PDF,
            evidence_level=EvidenceLevel.FULLTEXT,
            file_sha256=digest,
        )
    )

    report = find_duplicate_cards(candidate, [existing])
    reasons = set(report.matches[0].reasons)

    assert DuplicateReason.SOURCE_URL in reasons
    assert DuplicateReason.FILE_SHA256 in reasons
    assert DuplicateReason.TITLE_AND_YEAR in reasons
    assert DuplicateReason.COMPETITION_PAPER_CODE in reasons


def test_duplicate_detection_matches_competition_identity() -> None:
    existing = make_competition_card(card_id="paper_existing")
    candidate = make_competition_card(
        card_id="paper_candidate",
        title="Completely different title",
    )

    report = find_duplicate_cards(candidate, [existing])

    assert DuplicateReason.COMPETITION_PAPER_CODE in report.matches[0].reasons


def test_duplicate_detection_can_exclude_current_card() -> None:
    card = make_competition_card(card_id="paper_existing")

    report = find_duplicate_cards(card, [card], exclude_card_id=card.card_id)

    assert report.is_duplicate is False


def test_academic_card_title_and_year_can_match() -> None:
    def academic(card_id: str, title: str) -> PaperCard:
        return PaperCard(
            card_id=card_id,
            paper_kind=PaperKind.ACADEMIC_RESEARCH,
            title=title,
            publication_year=2024,
            sources=[
                PaperSource(
                    source_type=SourceType.MANUAL,
                    evidence_level=EvidenceLevel.ABSTRACT_ONLY,
                )
            ],
            academic=AcademicMetadata(venue="Example Journal"),
        )

    report = find_duplicate_cards(
        academic("paper_candidate", "Robust Scheduling"),
        [academic("paper_existing", "Robust-Scheduling")],
    )

    assert report.matches[0].reasons == (DuplicateReason.TITLE_AND_YEAR,)
