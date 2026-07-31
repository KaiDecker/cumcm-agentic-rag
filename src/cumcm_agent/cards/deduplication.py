"""Duplicate detection for paper cards."""

from __future__ import annotations

import unicodedata
from enum import StrEnum
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import Field

from cumcm_agent.cards.schemas import CardModel, PaperCard


class DuplicateReason(StrEnum):
    """Signals that may indicate two cards represent the same paper."""

    CARD_ID = "card_id"
    DOI = "doi"
    SOURCE_URL = "source_url"
    FILE_SHA256 = "file_sha256"
    TITLE_AND_YEAR = "title_and_year"
    COMPETITION_PAPER_CODE = "competition_paper_code"


class DuplicateMatch(CardModel):
    """One existing card matching a candidate card."""

    matched_card_id: str
    reasons: tuple[DuplicateReason, ...] = Field(min_length=1)


class DuplicateReport(CardModel):
    """All duplicate candidates found for one paper card."""

    candidate_card_id: str
    matches: tuple[DuplicateMatch, ...] = ()

    @property
    def is_duplicate(self) -> bool:
        """Return whether at least one matching existing card was found."""

        return bool(self.matches)


def normalize_title(title: str) -> str:
    """Normalize a title for conservative duplicate comparison."""

    normalized = unicodedata.normalize("NFKC", title).casefold()
    return "".join(
        character
        for character in normalized
        if not character.isspace() and not unicodedata.category(character).startswith(("P", "Z"))
    )


def normalize_url(url: object) -> str:
    """Normalize a URL without changing its semantic query parameters."""

    parsed = urlsplit(str(url).strip())
    scheme = parsed.scheme.casefold()
    hostname = (parsed.hostname or "").casefold()

    port = parsed.port
    if port is not None and not (
        (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
    ):
        netloc = f"{hostname}:{port}"
    else:
        netloc = hostname

    path = parsed.path.rstrip("/")
    query = urlencode(sorted(parse_qsl(parsed.query, keep_blank_values=True)), doseq=True)
    return urlunsplit((scheme, netloc, path, query, ""))


def _competition_identity(card: PaperCard) -> tuple[str, int, str, str] | None:
    metadata = card.competition
    if metadata is None or metadata.paper_code is None:
        return None

    return (
        metadata.contest_name.casefold(),
        card.publication_year,
        metadata.problem_code.casefold(),
        metadata.paper_code.casefold(),
    )


def _source_dois(card: PaperCard) -> set[str]:
    return {source.doi for source in card.sources if source.doi is not None}


def _source_urls(card: PaperCard) -> set[str]:
    return {
        normalize_url(source.source_url) for source in card.sources if source.source_url is not None
    }


def _source_hashes(card: PaperCard) -> set[str]:
    return {source.file_sha256 for source in card.sources if source.file_sha256 is not None}


def find_duplicate_cards(
    candidate: PaperCard,
    existing_cards: list[PaperCard],
    *,
    exclude_card_id: str | None = None,
) -> DuplicateReport:
    """Compare a candidate card with existing cards using stable identifiers."""

    candidate_dois = _source_dois(candidate)
    candidate_urls = _source_urls(candidate)
    candidate_hashes = _source_hashes(candidate)
    candidate_title = normalize_title(candidate.title)
    candidate_competition_identity = _competition_identity(candidate)

    matches: list[DuplicateMatch] = []

    for existing in existing_cards:
        if exclude_card_id is not None and existing.card_id == exclude_card_id:
            continue

        reasons: list[DuplicateReason] = []

        if candidate.card_id == existing.card_id:
            reasons.append(DuplicateReason.CARD_ID)

        if candidate_dois & _source_dois(existing):
            reasons.append(DuplicateReason.DOI)

        if candidate_urls & _source_urls(existing):
            reasons.append(DuplicateReason.SOURCE_URL)

        if candidate_hashes & _source_hashes(existing):
            reasons.append(DuplicateReason.FILE_SHA256)

        if (
            candidate.publication_year == existing.publication_year
            and candidate_title
            and candidate_title == normalize_title(existing.title)
        ):
            reasons.append(DuplicateReason.TITLE_AND_YEAR)

        existing_competition_identity = _competition_identity(existing)
        if (
            candidate_competition_identity is not None
            and candidate_competition_identity == existing_competition_identity
        ):
            reasons.append(DuplicateReason.COMPETITION_PAPER_CODE)

        if reasons:
            matches.append(
                DuplicateMatch(
                    matched_card_id=existing.card_id,
                    reasons=tuple(reasons),
                )
            )

    matches.sort(key=lambda match: match.matched_card_id)
    return DuplicateReport(candidate_card_id=candidate.card_id, matches=tuple(matches))
