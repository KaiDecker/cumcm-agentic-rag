# CUMCM Agentic RAG project handoff

**Last updated:** 2026-08-05
**Repository:** `KaiDecker/cumcm-agentic-rag`
**Default branch:** `main`
**Current main:** `8af2d33 feat(cards): add PaperCard review and publication (#22)`
**Active PR23 branch:** `feat/paper-card-lexical-retrieval`
**Confirmed main baseline:** 342 tests passed; GitHub Python quality gate passed
**PR23 validation:** pending execution in the user's complete checkout

Read `../AGENTS.md` first for persistent collaboration and delivery rules. Read
`project-history.md` for PR1–PR22 history and `roadmap.md` for future work.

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
→ fingerprint-bound PaperCard review and publication
→ PR23: lexical retrieval and metadata filters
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
| 22 | PaperCard review/publication and docs repair | `8af2d33` | Complete |
| 23 | Lexical retrieval and metadata filters | pending | Current |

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

## PR22 result

PR22 added:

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

PR22 does not call a model, automatically review real private artifacts, or
automatically publish existing drafts. Retrieval begins in PR23.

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
- promoted pages, PaperCard drafts, publication provenance, and lexical indexes;
- private identifiers, exact hashes, review notes, model outputs, and `.env`.

## PR23 scope

PR23 adds a deterministic lexical baseline over only `published` and `trusted`
PaperCards. The index lives under `data/private/retrieval/paper_cards`, binds to
the exact eligible-card corpus and ranking configuration, and is rebuilt
atomically. Search supports strict metadata filters, Chinese/English lexical
normalization, BM25-style field weighting, field score explanations, and method
evidence back-links. Missing or stale indexes block search. PR23 does not call an
LLM, create embeddings, retrieve drafts, or implement the Agentic RAG planner.

## Validation before merge

Run in the complete checkout:

```powershell
.\scripts\format.ps1
.\scripts\lint.ps1
.\scripts\test.ps1
git diff --check
```

Then perform limited retrieval acceptance without exposing private card content:

1. run `build` and confirm `CREATED` or `UPDATED`;
2. run `status` and confirm `current`;
3. search one Chinese query and inspect deterministic field contributions;
4. search with year, contest, problem, evidence, and method filters;
5. repeat `build` and confirm `REUSED` with the same index ID;
6. change or add one formal card and confirm `status` becomes `stale`;
7. confirm search refuses the stale index, then rebuild;
8. retain exact private titles, identifiers, hashes, and result content locally.

Before merge, replace the pending PR23 validation line at the top with exact Ruff,
mypy, pytest, `git diff --check`, CI, and limited local retrieval acceptance
results that do not expose private card content.

## Next milestone

PR24 is the evidence-grounded Agentic RAG query flow over the PR23 retrieval
contract. It must preserve citation verification and evidence-insufficient
refusal behavior.

## Session resume checklist

1. Read `AGENTS.md`, this file, `roadmap.md`, and `CHANGELOG.md`.
2. Run `git branch --show-current`, `git status --short`, and recent `git log`.
3. Confirm the real main HEAD and reconcile it with this file.
4. Activate `.venv` and run the quality baseline.
5. Never stage `.env` or `data/private`.
6. Use synthetic fixtures for automated tests.
7. Never auto-adjudicate or auto-publish real private artifacts.
8. Never allow draft, reviewed-but-unpublished, or archived cards into retrieval.
9. Update docs and exact validation before every merge.
10. Use `scripts/export-agent-context.ps1` when a later conversation lacks local
    files; do not upload a repository ZIP.
