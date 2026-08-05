from __future__ import annotations

from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


def test_required_project_documents_are_present_and_nonempty() -> None:
    required = (
        "AGENTS.md",
        "CHANGELOG.md",
        "README.md",
        "docs/PROJECT_HANDOFF.md",
        "docs/architecture.md",
        "docs/index.md",
        "docs/paper-card-review-publication.md",
        "docs/paper-card-lexical-retrieval.md",
        "docs/agentic-rag-query-flow.md",
        "docs/evaluation.md",
        "docs/retrieval-agent-evaluation.md",
        "docs/project-history.md",
        "docs/roadmap.md",
        "docs/security.md",
        ".github/pull_request_template.md",
    )

    for relative_path in required:
        path = REPOSITORY_ROOT / relative_path
        assert path.is_file(), relative_path
        assert path.read_text(encoding="utf-8").strip(), relative_path


def test_runtime_paper_cards_are_gitignored() -> None:
    gitignore = (REPOSITORY_ROOT / ".gitignore").read_text(encoding="utf-8")

    assert "data/private/" in gitignore
    assert "data/cards/" in gitignore


def test_paper_card_review_commands_match_documentation() -> None:
    readme = (REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8")
    feature_doc = (REPOSITORY_ROOT / "docs" / "paper-card-review-publication.md").read_text(
        encoding="utf-8"
    )
    script = REPOSITORY_ROOT / "scripts" / "review_paper_cards.ps1"

    assert script.is_file()
    for command in (
        "list",
        "show",
        "approve",
        "reject",
        "request-correction",
        "add-note",
        "publish",
    ):
        assert command in feature_doc
    assert "review_paper_cards.ps1" in readme


def test_paper_card_lexical_retrieval_commands_match_documentation() -> None:
    readme = (REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8")
    feature_doc = (REPOSITORY_ROOT / "docs" / "paper-card-lexical-retrieval.md").read_text(
        encoding="utf-8"
    )
    script = REPOSITORY_ROOT / "scripts" / "search_paper_cards.ps1"

    assert script.is_file()
    for command in ("build", "status", "search"):
        assert command in feature_doc
    assert "search_paper_cards.ps1" in readme


def test_all_human_facing_markdown_is_chinese_first_bilingual() -> None:
    markdown_paths = [
        REPOSITORY_ROOT / "AGENTS.md",
        REPOSITORY_ROOT / "README.md",
        REPOSITORY_ROOT / "CHANGELOG.md",
        *(REPOSITORY_ROOT / ".github").rglob("*.md"),
        *(REPOSITORY_ROOT / "docs").rglob("*.md"),
    ]

    for path in sorted(set(markdown_paths)):
        text = path.read_text(encoding="utf-8")
        chinese_marker = "<!-- lang: zh-CN -->"
        english_marker = "<!-- lang: en -->"
        assert text.count(chinese_marker) == 1, path.relative_to(REPOSITORY_ROOT)
        assert text.count(english_marker) == 1, path.relative_to(REPOSITORY_ROOT)
        assert text.index(chinese_marker) < text.index(english_marker), path.relative_to(
            REPOSITORY_ROOT
        )
        chinese = text[
            text.index(chinese_marker) + len(chinese_marker) : text.index(english_marker)
        ]
        english = text[text.index(english_marker) + len(english_marker) :]
        assert any("\u4e00" <= character <= "\u9fff" for character in chinese), path.relative_to(
            REPOSITORY_ROOT
        )
        assert len(chinese.strip()) >= 80, path.relative_to(REPOSITORY_ROOT)
        assert len(english.strip()) >= 80, path.relative_to(REPOSITORY_ROOT)


def test_agentic_rag_commands_match_documentation() -> None:
    readme = (REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8")
    feature_doc = (REPOSITORY_ROOT / "docs" / "agentic-rag-query-flow.md").read_text(
        encoding="utf-8"
    )
    script = REPOSITORY_ROOT / "scripts" / "query_agentic_rag.ps1"

    assert script.is_file()
    assert "query_agentic_rag.ps1" in readme
    assert "query_agentic_rag.ps1" in feature_doc
    assert "-Execute" in readme
    assert "insufficient_evidence" in feature_doc


def test_retrieval_agent_evaluation_commands_match_documentation() -> None:
    readme = (REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8")
    strategy = (REPOSITORY_ROOT / "docs" / "evaluation.md").read_text(encoding="utf-8")
    feature_doc = (REPOSITORY_ROOT / "docs" / "retrieval-agent-evaluation.md").read_text(
        encoding="utf-8"
    )
    script = REPOSITORY_ROOT / "scripts" / "evaluate_retrieval_agent.ps1"
    dataset = REPOSITORY_ROOT / "evaluation" / "benchmarks" / "synthetic-v1.json"
    ci_workflow = REPOSITORY_ROOT / ".github" / "workflows" / "ci.yml"

    assert script.is_file()
    assert ci_workflow.is_file()
    assert dataset.is_file()
    assert "evaluate_retrieval_agent.ps1" in readme
    assert "evaluate_retrieval_agent.ps1" in strategy
    assert "evaluate_retrieval_agent.ps1" in feature_doc
    assert "synthetic-v1.json" in strategy
    assert "Recall@K" in feature_doc
    assert "cumcm_agent.evaluation.cli" in ci_workflow.read_text(encoding="utf-8")


def test_bilingual_markdown_uses_separator_without_wrapper_headings() -> None:
    paths = sorted(
        {
            *REPOSITORY_ROOT.glob("*.md"),
            *REPOSITORY_ROOT.glob(".github/**/*.md"),
            *REPOSITORY_ROOT.glob("docs/**/*.md"),
        }
    )
    chinese_marker = "<!-- lang: zh-CN -->"
    english_marker = "<!-- lang: en -->"

    for path in paths:
        text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
        if chinese_marker not in text and english_marker not in text:
            continue

        relative_path = path.relative_to(REPOSITORY_ROOT)
        assert text.count(chinese_marker) == 1, relative_path
        assert text.count(english_marker) == 1, relative_path
        assert "\n## 中文\n" not in text, relative_path
        assert "\n## English\n" not in text, relative_path

        chinese_index = text.index(chinese_marker)
        english_index = text.index(english_marker)
        assert chinese_index < english_index, relative_path

        between = text[chinese_index + len(chinese_marker) : english_index]
        assert "\n---\n" in between, relative_path
