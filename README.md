# CUMCM Agentic RAG

Auditable Agentic RAG infrastructure for mathematical-modeling research and
decision support.

The project emphasizes provenance, historical availability, review, and
citation fidelity. It is not an automatic competition-answer generator.

## Current capabilities

```text
private PDF registration and manifest
→ page-aware extraction and corpus audit
→ deterministic structural segmentation
→ suspicious-page visual queue
→ OpenAI, Qwen, or third-party Codex visual enhancement
→ fingerprint-bound human visual review
→ approved visual-page promotion
→ promotion-aware re-segmentation
→ private PaperCard draft generation
→ fingerprint-bound PaperCard review and formal publication
→ deterministic PaperCard lexical retrieval and metadata filtering
```

The Agentic RAG query flow is planned after the lexical baseline is evaluated.

## Development environment

- Python 3.11+
- Windows PowerShell scripts under `scripts/`
- project dependencies and quality tools from `pyproject.toml`

Typical setup:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

Quality checks:

```powershell
.\scripts\format.ps1
.\scripts\lint.ps1
.\scripts\test.ps1
git diff --check
```

## LLM routing profiles

```text
openai            text OpenAI       vision OpenAI
deepseek_qwen     text DeepSeek     vision Qwen
qwen              text Qwen         vision Qwen
third_party_codex text Codex CLI    vision Codex CLI
```

There is no silent provider fallback. Third-party Codex uses the user's local
Codex CLI provider configuration and is not represented as an official OpenAI
request.

## Visual review and promotion

```powershell
.\scripts\review_visual_enhancements.ps1 list
.\scripts\review_visual_enhancements.ps1 show <queue_item_id>
.\scripts\review_visual_enhancements.ps1 approve <queue_item_id> `
    --reviewer "local-reviewer"

.\scripts\promote_approved_visual_pages.ps1
.\scripts\promote_approved_visual_pages.ps1 -Execute
```

Promotion never overwrites extraction or visual artifacts. See
`docs/visual-review-adjudication.md` and `docs/approved-visual-promotion.md`.

## Promotion-aware segmentation

Preview:

```powershell
.\scripts\segment_pdf_corpus.ps1 `
    -DocumentId "document_demo" `
    -UseApprovedVisualPromotions `
    -DryRun
```

Explicitly replace an old segmentation artifact:

```powershell
.\scripts\segment_pdf_corpus.ps1 `
    -DocumentId "document_demo" `
    -UseApprovedVisualPromotions `
    -Overwrite
```

See `docs/promotion-aware-segmentation.md`.

## Private PaperCard drafts

Preview without a model call:

```powershell
.\scripts\generate_paper_card_drafts.ps1 `
    -DocumentId @("document_demo") `
    -Profile deepseek_qwen
```

Only `-Execute` calls the selected text model. Drafts remain under
`data/private/card_drafts/papers` with `review_status=draft` and do not enter
retrieval. See `docs/segmentation-aware-card-drafts.md`.

## PaperCard review and publication

```powershell
.\scripts\review_paper_cards.ps1 list
.\scripts\review_paper_cards.ps1 show document_demo

.\scripts\review_paper_cards.ps1 approve document_demo `
    --reviewer "local-reviewer" `
    --note "Compared the methods and cited chunks with the source." `
    --acknowledge-all-warnings

.\scripts\review_paper_cards.ps1 publish document_demo
```

`list` reports review state and an independent `published=yes|no` flag for the
exact current draft. Review events are append-only and bound to the exact current
draft SHA-256. Publication repeats source/evidence checks and accepts only an
effective human approval. Automated-verifier events cannot publish. See
`docs/paper-card-review-publication.md`.

## PaperCard lexical retrieval

Build or reuse the private lexical index:

```powershell
.\scripts\search_paper_cards.ps1 build
.\scripts\search_paper_cards.ps1 status
```

Search published or trusted PaperCards:

```powershell
.\scripts\search_paper_cards.ps1 search `
    --query "动态规划 生产检测"

.\scripts\search_paper_cards.ps1 search `
    --query "贝叶斯 次品率" `
    --year-from 2020 `
    --contest CUMCM `
    --problem-code B `
    --method "贝叶斯估计"
```

The baseline uses deterministic Unicode normalization and BM25-style field
ranking. It has no embedding-provider dependency. Search refuses missing or
stale indexes, returns field-level score contributions, and exposes evidence
back-links for matched methods. Only `published` or `trusted` cards are indexed;
private drafts, reviewed-but-unpublished cards, and archived cards are excluded.
See `docs/paper-card-lexical-retrieval.md`.

## Private-data boundary

Do not commit PDFs, extracted text, images, segmentation, review ledgers,
PaperCard drafts, locally published cards, publication provenance, exact private
identifiers/hashes, review notes, `.env`, keys, or local provider configuration.
Both `data/private/` and `data/cards/` are runtime data and are Git-ignored.
Automated tests use synthetic temporary data only.

## Documentation

Start with:

- `AGENTS.md` for durable collaboration and delivery rules;
- `docs/index.md` for the documentation map;
- `docs/PROJECT_HANDOFF.md` for current state;
- `docs/project-history.md` for PR1 onward;
- `docs/roadmap.md` for future milestones;
- `CHANGELOG.md` for concise changes.

When local context is missing, generate a pasteable report instead of uploading
a repository archive:

```powershell
.\scripts\export-agent-context.ps1 `
    -Files @(
        "src\cumcm_agent\cards\review_publication_service.py",
        "tests\unit\test_paper_card_review_publication.py"
    ) `
    -OutputPath ".agent-context.txt"
```
