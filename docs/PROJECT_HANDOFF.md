# CUMCM Agentic RAG project handoff

**Last updated:** 2026-08-05
**Repository:** `KaiDecker/cumcm-agentic-rag`
**Default branch:** `main`
**Latest confirmed main before PR22:** `b0a36f8 feat(cards): generate drafts from current segmentation (#21)`
**PR22 target branch:** `feat/paper-card-review-publication`
**Confirmed main baseline:** 329 tests passed
**PR22 final validation:** pending execution in the user's complete checkout

Read `../AGENTS.md` first for persistent collaboration and delivery rules. Read
`project-history.md` for PR1–PR21 history and `roadmap.md` for future work.

## Purpose

The project is an auditable Agentic RAG system for mathematical-modeling
research and decision support. It is not an automatic competition-answer
generator. Evidence provenance, historical availability, uncertainty, and human
review are required design properties.

## Current architecture

```text
private PDF
→ document registry and manifest
→ page-aware extraction
→ corpus audit and deterministic segmentation
→ visual-review queue
→ capability-routed visual enhancement
→ fingerprint-bound human visual adjudication
→ approved visual-page promotion
→ promotion-aware re-segmentation
→ private PaperCard draft generation
→ PR22: fingerprint-bound PaperCard review and publication
→ next: lexical retrieval and metadata filters
→ later: Agentic RAG, evaluation, API/UI/release
```

The original PDF is the highest-authority source for formulas, tables, diagrams,
and code. Model output is derived evidence and never silently overwrites source
artifacts.

## Completed milestones

| PR | Milestone | Commit | Status |
|---:|---|---|---|
| 1 | Typed configuration and structured logging | `3334f23` | Complete |
| 2 | Python quality gate | `3d341cd` | Complete |
| 3 | PaperCard domain models | `6570e14` | Complete |
| 4 | Project handoff guide | `160ba18` | Complete |
| 5 | JSON PaperCard repository | `d3d2ee1` | Complete |
| 6 | Source document registry | `8bed507` | Complete |
| 7 | Page-aware PDF extraction | `c20969e` | Complete |
| 8 | PDF ingestion pipeline | `3dc76b3` | Complete |
| 9 | PDF-pipeline handoff update | `4b03e23` | Complete |
| 10 | PDF corpus audit | `226e209` | Complete |
| 11 | Deterministic paper segmentation | `65a8b6d` | Complete |
| 12 | PDF manifest workflow | `92e9b33` | Complete |
| 13 | Visual-review queue | `8ada89f` | Complete |
| 14 | Provider-neutral LLM abstraction | `39c6974` | Complete |
| 15 | OpenAI and Qwen visual enhancement | `1956015` | Complete |
| 16 | Capability-based routing | `9ec5106` | Complete |
| 17 | Third-party Codex CLI bridge | `990a72d` | Complete |
| 18 | Visual human adjudication | `cecb08b` | Complete |
| 19 | Approved visual-page promotion | `fbc3ab9` | Complete |
| 20 | Promotion-aware segmentation | `0ac3a4d` | Complete |
| 21 | Private PaperCard drafts | `b0a36f8` | Complete |
| 22 | PaperCard review/publication and docs repair | pending | Current |

## Current LLM routing

```text
openai
  text   → OpenAI
  vision → OpenAI

deepseek_qwen
  text   → DeepSeek
  vision → Qwen

qwen
  text   → Qwen
  vision → Qwen

third_party_codex
  text   → user's Codex CLI configuration
  vision → user's Codex CLI configuration
```

Text and vision may use different provider settings. There is no silent
fallback. Third-party Codex provenance remains distinct from official OpenAI
calls.

## Current private-corpus boundary

Repository records preserve the following historical aggregate only:

- accepted private corpus: 108 PDFs from 2018–2024;
- before later local processing, corpus audit recorded 75 ready, 33 review, and
  0 blocked;
- initial visual-review queue recorded 134 issue items across 33 documents.

Live counts must be read from the user's local ignored artifacts. Do not infer
current private state from this document or old conversation notes. Exact private
identifiers, hashes, content, warnings, and reviewer notes must remain uncommitted.

## PR22 scope

PR22 adds:

- `list`, `show`, `approve`, `reject`, `request-correction`, `add-note`, and
  `publish` for private PaperCard drafts;
- deterministic checks of draft payload, publication fields, current
  segmentation, current input manifest, included chunk IDs, and method evidence;
- explicit warning acknowledgement;
- append-only JSONL review ledger and CSV projection;
- decision attribution as `human`, `automated_verifier`, or `human_override`;
- stale-decision detection from exact draft SHA-256;
- human-only publication authorization;
- atomic public-card write, private publication provenance, rollback on
  provenance failure, and idempotent reuse;
- reconstructed PR1–PR21 documentation and durable documentation rules.

PR22 does not build retrieval, call a model, automatically review real private
artifacts, or automatically publish existing drafts.

## PaperCard trust boundary

```text
AI-generated private draft
→ deterministic structural/provenance report
→ reviewer compares claims with cited evidence and original PDF
→ exact-byte approval
→ fresh publication-time verification
→ published PaperCard
```

An automated verifier can produce a review event for future measurement, but it
cannot authorize publication. Approval becomes stale when draft bytes change.
Changing segmentation or the input manifest blocks publication even if the draft
file itself did not change.

## Public/private boundary

Safe to commit:

- code, schemas, synthetic tests, and public documentation;
- fictional IDs and content;
- aggregate anonymous acceptance results;
- reviewed summary cards that do not reproduce full private source text.

Keep private:

- PDFs, images, extraction, segmentation, manifests, visual artifacts;
- visual and card review ledgers;
- promoted pages, PaperCard drafts, and publication provenance;
- private identifiers, exact hashes, review notes, model outputs, and `.env`.

## Validation before merge

Run in the complete checkout:

```powershell
.\scripts\format.ps1
.\scripts\lint.ps1
.\scripts\test.ps1
git diff --check
```

Then perform limited manual acceptance on synthetic or deliberately selected
private drafts, one document at a time:

1. `list` and `show` the draft;
2. compare important claims and evidence anchors with the source;
3. approve with a reason and explicit warning acknowledgement;
4. repeat the same command and confirm event reuse;
5. publish and confirm a public `review_status=published` card;
6. repeat publication and confirm reuse;
7. change no private evidence during the acceptance run;
8. retain exact IDs, hashes, and notes only in private artifacts.

Before merge, replace the pending PR22 validation line at the top with exact Ruff,
mypy, pytest, `git diff --check`, CI, and anonymous manual acceptance results.

## Next milestone

PR23 is lexical retrieval and metadata filtering over only `published` and
`trusted` cards. It must not retrieve private drafts, reviewed-but-unpublished
cards, or archived cards.

## Session resume checklist

1. Read `AGENTS.md`, this file, `roadmap.md`, and `CHANGELOG.md`.
2. Run `git branch --show-current`, `git status --short`, and recent `git log`.
3. Confirm the real main HEAD and reconcile it with this file.
4. Activate `.venv` and run the quality baseline.
5. Never stage `.env` or `data/private`.
6. Use synthetic fixtures for automated tests.
7. Never auto-adjudicate or auto-publish real private artifacts.
8. Update docs and exact validation before every merge.
9. Use `scripts/export-agent-context.ps1` when a later conversation lacks local
   files; do not upload a repository ZIP.
