"""Tests for the JSON paper-card repository."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from cumcm_agent.cards import (
    CardAlreadyExistsError,
    CardDataError,
    CardNotFoundError,
    CardQuery,
    CompetitionMetadata,
    EvidenceLevel,
    JsonPaperCardRepository,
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
    title: str = "基于蒙特卡洛模拟的动态调度",
    review_status: ReviewStatus = ReviewStatus.PUBLISHED,
    paper_code: str = "B217",
) -> PaperCard:
    return PaperCard(
        card_id=card_id,
        paper_kind=PaperKind.COMPETITION_SOLUTION,
        title=title,
        publication_year=year,
        sources=[
            PaperSource(
                source_type=SourceType.UPLOADED_PDF,
                evidence_level=EvidenceLevel.FULLTEXT,
                file_sha256=(card_id.encode("utf-8").hex() + "0" * 64)[:64],
            )
        ],
        competition=CompetitionMetadata(
            contest_name="CUMCM",
            problem_code="B",
            paper_code=paper_code,
        ),
        review_status=review_status,
    )


def test_repository_saves_and_loads_utf8_json(tmp_path: Path) -> None:
    repository = JsonPaperCardRepository(tmp_path / "cards")
    card = make_card()

    path = repository.save(card)
    restored = repository.get(card.card_id)

    assert path == (
        (tmp_path / "cards").resolve() / "papers" / "competition" / "2018" / "paper_2018_b217.json"
    )
    assert restored == card
    assert "蒙特卡洛" in path.read_text(encoding="utf-8")


def test_repository_refuses_implicit_overwrite(tmp_path: Path) -> None:
    repository = JsonPaperCardRepository(tmp_path / "cards")
    card = make_card()
    repository.save(card)

    with pytest.raises(CardAlreadyExistsError):
        repository.save(card)


def test_repository_overwrites_and_moves_canonical_path(tmp_path: Path) -> None:
    repository = JsonPaperCardRepository(tmp_path / "cards")
    original = make_card()
    old_path = repository.save(original)
    updated = make_card(year=2019, title="Updated title")

    new_path = repository.save(updated, overwrite=True)

    assert old_path.exists() is False
    assert new_path.parent.name == "2019"
    assert repository.get(updated.card_id).title == "Updated title"


def test_repository_lists_cards_in_stable_order(tmp_path: Path) -> None:
    repository = JsonPaperCardRepository(tmp_path / "cards")
    repository.save(make_card(card_id="paper_2020_b002", year=2020, paper_code="B002"))
    repository.save(make_card(card_id="paper_2018_b217", year=2018))
    repository.save(make_card(card_id="paper_2020_b001", year=2020, paper_code="B001"))

    assert [card.card_id for card in repository.list_cards()] == [
        "paper_2018_b217",
        "paper_2020_b001",
        "paper_2020_b002",
    ]


def test_repository_applies_query_before_returning_cards(tmp_path: Path) -> None:
    repository = JsonPaperCardRepository(tmp_path / "cards")
    repository.save(make_card(card_id="paper_2018_b217", year=2018))
    repository.save(
        make_card(
            card_id="paper_2020_b001",
            year=2020,
            paper_code="B001",
            review_status=ReviewStatus.ARCHIVED,
        )
    )

    query = CardQuery(simulation_year=2019, include_archived=False)

    assert [card.card_id for card in repository.list_cards(query)] == ["paper_2018_b217"]
    assert repository.count(query) == 1


def test_repository_delete_removes_card(tmp_path: Path) -> None:
    repository = JsonPaperCardRepository(tmp_path / "cards")
    card = make_card()
    repository.save(card)

    repository.delete(card.card_id)

    with pytest.raises(CardNotFoundError):
        repository.get(card.card_id)


def test_repository_rejects_invalid_json(tmp_path: Path) -> None:
    repository = JsonPaperCardRepository(tmp_path / "cards")
    path = tmp_path / "cards" / "papers" / "competition" / "2018" / "paper_broken.json"
    path.parent.mkdir(parents=True)
    path.write_text("{not-json", encoding="utf-8")

    with pytest.raises(CardDataError):
        repository.list_cards()


def test_repository_rejects_filename_card_id_mismatch(tmp_path: Path) -> None:
    repository = JsonPaperCardRepository(tmp_path / "cards")
    card = make_card()
    path = tmp_path / "cards" / "papers" / "competition" / "2018" / "paper_wrong_name.json"
    path.parent.mkdir(parents=True)
    path.write_text(card.model_dump_json(), encoding="utf-8")

    with pytest.raises(CardDataError, match="filename must be"):
        repository.list_cards()


def test_atomic_save_leaves_no_temporary_files(tmp_path: Path) -> None:
    repository = JsonPaperCardRepository(tmp_path / "cards")
    repository.save(make_card())

    assert list((tmp_path / "cards").rglob("*.tmp")) == []


def test_repository_duplicate_report_excludes_saved_card_itself(tmp_path: Path) -> None:
    repository = JsonPaperCardRepository(tmp_path / "cards")
    existing = make_card()
    repository.save(existing)
    candidate = make_card(
        card_id="paper_candidate",
        title=existing.title,
        paper_code="B217",
    )

    report = repository.find_duplicates(candidate)

    assert report.is_duplicate is True
    assert report.matches[0].matched_card_id == existing.card_id


def test_repository_writes_valid_json_object(tmp_path: Path) -> None:
    repository = JsonPaperCardRepository(tmp_path / "cards")
    path = repository.save(make_card())

    payload = json.loads(path.read_text(encoding="utf-8"))

    assert payload["card_id"] == "paper_2018_b217"
    assert payload["paper_kind"] == "competition_solution"


def test_repository_loads_static_fixture_card(tmp_path: Path) -> None:
    fixture = Path(__file__).resolve().parents[1] / "fixtures" / "cards" / "paper_2018_b217.json"
    target = tmp_path / "cards" / "papers" / "competition" / "2018" / fixture.name
    target.parent.mkdir(parents=True)
    shutil.copy2(fixture, target)

    repository = JsonPaperCardRepository(tmp_path / "cards")
    cards = repository.list_cards()

    assert len(cards) == 1
    assert cards[0].card_id == "paper_2018_b217"
    assert cards[0].is_publishable is True
