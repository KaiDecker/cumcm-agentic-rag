"""Tests for deterministic lexical retrieval over formal PaperCards."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from cumcm_agent.cards.enums import (
    EvidenceLevel,
    MethodRole,
    PaperKind,
    ReviewStatus,
    SourceType,
)
from cumcm_agent.cards.lexical_retrieval_cli import main as lexical_cli_main
from cumcm_agent.cards.lexical_retrieval_exceptions import (
    PaperCardLexicalIndexError,
    PaperCardLexicalIndexStaleError,
)
from cumcm_agent.cards.lexical_retrieval_schemas import (
    LexicalIndexState,
    LexicalIndexWriteAction,
    PaperCardLexicalSearchRequest,
)
from cumcm_agent.cards.lexical_retrieval_service import (
    PaperCardLexicalRetrievalService,
    normalize_lexical_text,
    tokenize_lexical_text,
)
from cumcm_agent.cards.repository import JsonPaperCardRepository
from cumcm_agent.cards.schemas import (
    AcademicMetadata,
    CompetitionMetadata,
    EvidenceLocation,
    MethodMention,
    PaperCard,
    PaperSource,
)


def make_card(
    *,
    card_id: str,
    title: str,
    year: int = 2020,
    review_status: ReviewStatus = ReviewStatus.PUBLISHED,
    summary: str = "",
    keywords: list[str] | None = None,
    method_name: str = "动态规划",
    normalized_method_name: str | None = None,
    used_for: str = "求解多阶段决策问题",
    contest_name: str = "CUMCM",
    problem_code: str = "B",
    evidence_level: EvidenceLevel = EvidenceLevel.FULLTEXT,
    paper_kind: PaperKind = PaperKind.COMPETITION_SOLUTION,
) -> PaperCard:
    competition = None
    academic = None
    if paper_kind is PaperKind.COMPETITION_SOLUTION:
        competition = CompetitionMetadata(
            contest_name=contest_name,
            problem_code=problem_code,
            paper_code=f"{problem_code}{year}",
            subquestions=["设计检测和优化方案"],
        )
    else:
        academic = AcademicMetadata(
            venue="Synthetic Modeling Journal",
            research_contributions=["A deterministic optimization baseline"],
        )

    return PaperCard(
        card_id=card_id,
        paper_kind=paper_kind,
        title=title,
        publication_year=year,
        sources=[
            PaperSource(
                source_type=SourceType.UPLOADED_PDF,
                evidence_level=evidence_level,
                file_sha256=(card_id.encode("utf-8").hex() + "0" * 64)[:64],
            )
        ],
        summary=summary,
        keywords=keywords or [],
        problem_types=["生产决策"],
        task_types=["组合优化"],
        problem_context="企业需要设计检测、拆解和生产策略。",
        research_objective="最大化期望利润。",
        model_chain=["构建状态模型", "使用优化算法求解"],
        methods_used=[
            MethodMention(
                name=method_name,
                normalized_name=normalized_method_name,
                role=MethodRole.OPTIMIZER,
                used_for=used_for,
                evidence_locations=[
                    EvidenceLocation(
                        source_id=f"source_{card_id.removeprefix('paper_')}",
                        page_start=8,
                        page_end=9,
                        section="模型求解",
                        source_anchor=f"chunk_{card_id.removeprefix('paper_')}_0012",
                    )
                ],
            )
        ],
        actual_validation=["与枚举基线进行比较。"],
        reusable_parts=["状态转移和记忆化求解框架。"],
        competition=competition,
        academic=academic,
        review_status=review_status,
    )


def make_service(
    tmp_path: Path,
) -> tuple[PaperCardLexicalRetrievalService, JsonPaperCardRepository]:
    card_root = tmp_path / "cards"
    service = PaperCardLexicalRetrievalService(
        tmp_path / "private",
        card_root=card_root,
    )
    return service, JsonPaperCardRepository(card_root)


def test_normalizer_applies_nfkc_casefold_and_whitespace() -> None:
    assert normalize_lexical_text("  \uff22\uff2d\uff12\uff15   MODEL  ") == "bm25 model"


def test_tokenizer_emits_english_tokens_and_chinese_bigrams() -> None:
    assert tokenize_lexical_text("Dynamic 动态规划") == (
        "dynamic",
        "动态规划",
        "动态",
        "态规",
        "规划",
    )


def test_build_indexes_only_published_and_trusted_cards(tmp_path: Path) -> None:
    service, repository = make_service(tmp_path)
    repository.save(
        make_card(
            card_id="paper_2020_b001",
            title="Published",
            review_status=ReviewStatus.PUBLISHED,
        )
    )
    repository.save(
        make_card(card_id="paper_2020_b002", title="Trusted", review_status=ReviewStatus.TRUSTED)
    )
    repository.save(
        make_card(card_id="paper_2020_b003", title="Draft", review_status=ReviewStatus.DRAFT)
    )
    repository.save(
        make_card(card_id="paper_2020_b004", title="Reviewed", review_status=ReviewStatus.REVIEWED)
    )
    repository.save(
        make_card(card_id="paper_2020_b005", title="Archived", review_status=ReviewStatus.ARCHIVED)
    )

    result = service.build()

    assert result.action is LexicalIndexWriteAction.CREATED
    assert [document.card_id for document in result.index.documents] == [
        "paper_2020_b001",
        "paper_2020_b002",
    ]


def test_identical_build_reuses_exact_index(tmp_path: Path) -> None:
    service, repository = make_service(tmp_path)
    repository.save(make_card(card_id="paper_2020_b001", title="动态规划"))

    first = service.build()
    second = service.build()

    assert first.action is LexicalIndexWriteAction.CREATED
    assert second.action is LexicalIndexWriteAction.REUSED
    assert second.index.index_id == first.index.index_id
    assert second.index.generated_at == first.index.generated_at


def test_changed_corpus_updates_the_index(tmp_path: Path) -> None:
    service, repository = make_service(tmp_path)
    repository.save(make_card(card_id="paper_2020_b001", title="动态规划"))
    first = service.build()

    repository.save(make_card(card_id="paper_2021_b002", title="贝叶斯优化", year=2021))
    second = service.build()

    assert second.action is LexicalIndexWriteAction.UPDATED
    assert second.index.index_id != first.index.index_id
    assert second.index.document_count == 2


def test_status_reports_missing_current_and_stale(tmp_path: Path) -> None:
    service, repository = make_service(tmp_path)
    repository.save(make_card(card_id="paper_2020_b001", title="动态规划"))

    assert service.status().state is LexicalIndexState.MISSING
    service.build()
    assert service.status().state is LexicalIndexState.CURRENT

    repository.save(make_card(card_id="paper_2021_b002", title="贝叶斯优化", year=2021))
    assert service.status().state is LexicalIndexState.STALE


def test_status_detects_tampered_index_content(tmp_path: Path) -> None:
    service, repository = make_service(tmp_path)
    repository.save(make_card(card_id="paper_2020_b001", title="动态规划"))
    service.build()

    index_path = service.index_store.index_path
    payload = json.loads(index_path.read_text(encoding="utf-8"))
    payload["documents"][0]["title"] = "Tampered title"
    index_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    assert service.status().state is LexicalIndexState.STALE
    with pytest.raises(PaperCardLexicalIndexStaleError, match="stale"):
        service.search(PaperCardLexicalSearchRequest(query="动态规划"))


def test_search_requires_a_current_index(tmp_path: Path) -> None:
    service, repository = make_service(tmp_path)
    repository.save(make_card(card_id="paper_2020_b001", title="动态规划"))
    request = PaperCardLexicalSearchRequest(query="动态规划")

    with pytest.raises(PaperCardLexicalIndexError, match="build"):
        service.search(request)

    service.build()
    repository.save(make_card(card_id="paper_2021_b002", title="新增卡片", year=2021))
    with pytest.raises(PaperCardLexicalIndexStaleError, match="stale"):
        service.search(request)


def test_title_weight_outranks_summary_only_match(tmp_path: Path) -> None:
    service, repository = make_service(tmp_path)
    repository.save(
        make_card(
            card_id="paper_2020_b001",
            title="动态规划生产决策",
            summary="普通摘要",
        )
    )
    repository.save(
        make_card(
            card_id="paper_2021_b002",
            title="普通模型",
            year=2021,
            summary="动态规划生产决策",
            method_name="遗传算法",
        )
    )
    service.build()

    result = service.search(PaperCardLexicalSearchRequest(query="动态规划生产决策"))

    assert [hit.card_id for hit in result.hits[:2]] == [
        "paper_2020_b001",
        "paper_2021_b002",
    ]
    assert result.hits[0].field_contributions[0].field == "title"


def test_equal_scores_have_deterministic_year_and_id_tiebreaks(tmp_path: Path) -> None:
    service, repository = make_service(tmp_path)
    repository.save(make_card(card_id="paper_2020_b002", title="Monte Carlo", year=2020))
    repository.save(make_card(card_id="paper_2021_b002", title="Monte Carlo", year=2021))
    repository.save(make_card(card_id="paper_2021_b001", title="Monte Carlo", year=2021))
    service.build()

    result = service.search(PaperCardLexicalSearchRequest(query="Monte Carlo"))

    assert [hit.card_id for hit in result.hits] == [
        "paper_2021_b001",
        "paper_2021_b002",
        "paper_2020_b002",
    ]


def test_search_applies_year_contest_problem_and_simulation_filters(tmp_path: Path) -> None:
    service, repository = make_service(tmp_path)
    repository.save(
        make_card(
            card_id="paper_2019_b001",
            title="动态规划",
            year=2019,
            contest_name="CUMCM",
            problem_code="B",
        )
    )
    repository.save(
        make_card(
            card_id="paper_2021_a001",
            title="动态规划",
            year=2021,
            contest_name="MCM",
            problem_code="A",
        )
    )
    service.build()

    result = service.search(
        PaperCardLexicalSearchRequest(
            query="动态规划",
            publication_year_from=2019,
            publication_year_to=2020,
            simulation_year=2020,
            contest_name="cumcm",
            problem_code="b",
        )
    )

    assert [hit.card_id for hit in result.hits] == ["paper_2019_b001"]


def test_search_applies_kind_evidence_and_method_filters(tmp_path: Path) -> None:
    service, repository = make_service(tmp_path)
    repository.save(
        make_card(
            card_id="paper_2020_b001",
            title="贝叶斯生产优化",
            method_name="贝叶斯估计",
            normalized_method_name="Beta-Bernoulli 贝叶斯估计",
            evidence_level=EvidenceLevel.FULLTEXT,
        )
    )
    repository.save(
        make_card(
            card_id="paper_2020_academic",
            title="贝叶斯生产优化",
            method_name="贝叶斯估计",
            evidence_level=EvidenceLevel.ABSTRACT_ONLY,
            paper_kind=PaperKind.ACADEMIC_RESEARCH,
        )
    )
    service.build()

    result = service.search(
        PaperCardLexicalSearchRequest(
            query="贝叶斯优化",
            paper_kinds=(PaperKind.COMPETITION_SOLUTION,),
            evidence_levels=(EvidenceLevel.FULLTEXT,),
            methods=("贝叶斯估计",),
        )
    )

    assert [hit.card_id for hit in result.hits] == ["paper_2020_b001"]


def test_method_matches_produce_evidence_backlinks(tmp_path: Path) -> None:
    service, repository = make_service(tmp_path)
    repository.save(
        make_card(
            card_id="paper_2020_b001",
            title="生产优化",
            method_name="动态规划",
            used_for="求解多阶段检测与拆解路径",
        )
    )
    service.build()

    result = service.search(PaperCardLexicalSearchRequest(query="动态规划"))

    backlink = result.hits[0].evidence_backlinks[0]
    assert backlink.method_name == "动态规划"
    assert backlink.page_start == 8
    assert backlink.page_end == 9
    assert backlink.source_anchor == "chunk_2020_b001_0012"


def test_search_never_returns_nonformal_cards_even_if_index_is_tampered_in_memory(
    tmp_path: Path,
) -> None:
    service, repository = make_service(tmp_path)
    repository.save(make_card(card_id="paper_2020_b001", title="动态规划"))
    service.build()

    result = service.search(PaperCardLexicalSearchRequest(query="动态规划"))

    assert all(
        hit.review_status in {ReviewStatus.PUBLISHED, ReviewStatus.TRUSTED} for hit in result.hits
    )


def test_empty_result_is_valid_when_filters_remove_all_candidates(tmp_path: Path) -> None:
    service, repository = make_service(tmp_path)
    repository.save(make_card(card_id="paper_2020_b001", title="动态规划"))
    service.build()

    result = service.search(PaperCardLexicalSearchRequest(query="动态规划", contest_name="MCM"))

    assert result.total_candidates == 0
    assert result.hits == ()


def test_limit_is_applied_after_ranking(tmp_path: Path) -> None:
    service, repository = make_service(tmp_path)
    for index in range(3):
        repository.save(
            make_card(
                card_id=f"paper_202{index}_b00{index}",
                title="动态规划",
                year=2020 + index,
            )
        )
    service.build()

    result = service.search(PaperCardLexicalSearchRequest(query="动态规划", limit=2))

    assert len(result.hits) == 2
    assert [hit.rank for hit in result.hits] == [1, 2]


def test_cli_build_status_and_search_emit_json(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    private_root = tmp_path / "private"
    card_root = tmp_path / "cards"
    repository = JsonPaperCardRepository(card_root)
    repository.save(make_card(card_id="paper_2020_b001", title="动态规划"))
    common = ["--private-root", str(private_root), "--card-root", str(card_root)]

    assert lexical_cli_main([*common, "build", "--json"]) == 0
    build_payload = json.loads(capsys.readouterr().out)
    assert build_payload["action"] == "created"

    assert lexical_cli_main([*common, "status", "--json"]) == 0
    status_payload = json.loads(capsys.readouterr().out)
    assert status_payload["state"] == "current"

    assert lexical_cli_main([*common, "search", "--query", "动态规划", "--json"]) == 0
    search_payload = json.loads(capsys.readouterr().out)
    assert search_payload["hits"][0]["card_id"] == "paper_2020_b001"
