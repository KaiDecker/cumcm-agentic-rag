# CUMCM Agentic RAG Project Handoff

**Last updated:** 2026-08-03
**Repository:** `KaiDecker/cumcm-agentic-rag`
**Default branch:** `main`
**Latest confirmed main before PR #18:** `990a72d feat(llm): add third-party Codex CLI bridge (#17)`
**Current development branch:** `feat/visual-review-adjudication`
**Confirmed main baseline before PR #18:** Ruff and mypy passing, 265 pytest tests
**Current PR #18 local baseline before language-policy follow-up:** Ruff and mypy passing, 279 pytest tests
**Accepted private corpus:** 108 PDFs from 2018–2024

---

## 1. Project purpose

This project is an auditable Agentic RAG system for mathematical-modeling
research and decision support.

The intended product flow is:

```text
new problem
-> analyze tasks and constraints
-> retrieve reviewed paper and method evidence
-> compare modeling routes
-> expose evidence gaps and risks
-> request human approval
-> generate a cited decision report and coding handoff
```

It is not an automatic competition-answer generator. Evidence provenance,
uncertainty, historical availability, and human review are first-class
requirements.

---

## 2. Current architecture

```text
private PDF
-> document registry and manifest
-> page-aware text extraction
-> deterministic paper segmentation
-> corpus audit
-> visual-review queue
-> capability-routed visual enhancement
   -> OpenAI
   -> Qwen
   -> third-party Codex CLI
-> private visual-enhancement artifact
-> human adjudication ledger (PR #18)
-> later: canonical evidence
-> later: PaperCard drafts and review
-> later: retrieval and Agentic RAG
```

The original PDF page is always the highest-authority source for formulas,
tables, diagrams, and code.

Model output is derived evidence. It never overwrites the PDF, extraction, or
segmentation artifact.

---

## 3. Completed milestones

| PR | Milestone | Status |
|---:|---|---:|
| #1 | Typed configuration and structured logging | Complete |
| #2 | Python quality gate | Complete |
| #3 | PaperCard domain models | Complete |
| #4 | Project handoff documentation | Complete |
| #5 | JSON PaperCard repository | Complete |
| #6 | Source document registry | Complete |
| #7 | Page-aware PDF extraction | Complete |
| #8 | Private PDF ingestion pipeline | Complete |
| #10 | PDF corpus audit | Complete |
| #11 | Deterministic paper segmentation | Complete |
| #12 | Convention-based PDF manifest workflow | Complete |
| #13 | Deterministic visual-review queue | Complete |
| #14 | Provider-neutral LLM abstraction and DeepSeek adapter | Complete |
| #15 | OpenAI and Qwen visual enhancement | Complete |
| #16 | Capability-based provider routing | Complete |
| #17 | Generic third-party Codex CLI bridge | Complete |
| #18 | Visual-enhancement human adjudication | Current branch |

---

## 4. Current LLM routing

Four profiles are implemented:

```text
openai
  text   -> OpenAI
  vision -> OpenAI

deepseek_qwen
  text   -> DeepSeek
  vision -> Qwen

qwen
  text   -> Qwen
  vision -> Qwen

third_party_codex
  text   -> user's Codex CLI configuration
  vision -> user's Codex CLI configuration
```

Routing is capability-based. Text and vision may use different providers,
models, endpoints, key environment variables, and output limits.

There is no silent provider fallback.

Secrets remain in the process environment or ignored project-root `.env`.
Third-party gateway details remain in the user's local Codex configuration.

### Online acceptance

Qwen vision has completed:

- generated synthetic-image recognition;
- one selected private PDF page;
- structured artifact persistence;
- provenance and queue-state updates;
- `needs_review` handling.

The `deepseek_qwen` vision route shares the same Qwen adapter and visual
pipeline, so its vision capability is covered by that acceptance.

Do not claim live DeepSeek text acceptance unless a real text request is
recorded separately.

The third-party Codex multimodal route has completed:

- generated synthetic-image recognition;
- one selected private PDF page;
- JSON Schema output;
- private artifact persistence;
- provider and model provenance;
- `processed=1`, `needs_review=1`, `failed=0`.

Exact private document identifiers, page content, formulas, and warnings remain
outside committed documentation.

---

## 5. Private corpus state

Accepted corpus:

```text
2018: 14 PDFs
2019: 17 PDFs
2020: 18 PDFs
2021: 17 PDFs
2022: 13 PDFs
2023: 14 PDFs
2024: 15 PDFs
total: 108 PDFs
```

Current accepted outputs:

- 108 registered source documents;
- 108 page-aware extraction artifacts;
- 108 segmentation artifacts;
- corpus audit: 75 ready, 33 review, 0 blocked.

Initial visual-review queue:

```text
134 items
33 documents
73 sparse_text issue records
61 invalid_unicode issue records
```

Two known visual-enhancement artifacts completed real online acceptance. During
PR #18 manual adjudication, the Qwen artifact was approved after comparison with
the original PDF. The third-party Codex artifact received
`correction_requested` because its formulas were useful but its visible-page
transcription and review text were returned as English description rather than
source-language Chinese. Exact private identifiers and content remain in ignored
private records.

The final live queue counts must always be read from:

```text
data/private/visual_review/pdf/queue.jsonl
```

Do not infer final counts from old conversation notes.

---

## 6. PR #18: visual-review adjudication

PR #18 adds:

- `list`;
- `show`;
- `approve`;
- `reject`;
- `request-correction`;
- `add-note`;
- an append-only private JSONL/CSV review ledger;
- deterministic event identity and command idempotency;
- exact visual-artifact SHA-256 binding;
- automatic stale-decision detection;
- queue cache statuses for approved, rejected, and correction requested;
- comparison of extraction text, rendered image location, and structured
  visual result;
- unit tests using synthetic temporary artifacts only.

Private review history is stored under:

```text
data/private/visual_reviews/pdf/
```

The ledger is the human-review source of truth. Queue status is an operational
cache. A prior approval is invalid when the current visual artifact hash no
longer matches the reviewed hash.

PR #18 does not call a model and must not automatically act on the real private
artifacts during tests or patch application.

A manual acceptance finding added shared visual prompt version `visual-page-v2`.
It requires source-language transcription, Simplified-Chinese summaries and
warnings, preservation of source typos, and an explicit
`-RetryCorrectionRequested` switch before a correction-requested page can be
submitted again. A deterministic language check forces non-conforming output
back to human review rather than treating it as completed evidence.

Before merge, record the exact final Ruff, mypy, pytest, `git diff --check`, and
manual private acceptance results in this document and the PR body.

---

## 7. Public/private boundary

Safe to commit:

- source code;
- schemas and tests with synthetic fixtures;
- documentation;
- reviewed summary cards that do not reproduce copyrighted full text;
- evaluation labels without private source content.

Must remain private and ignored:

- original PDFs;
- private filenames and manifests;
- extracted full text;
- segmentation artifacts;
- visual-review queue;
- rendered pages;
- visual-enhancement artifacts;
- visual-review ledger;
- exact human-review notes tied to private pages;
- `.env`, API keys, gateway headers, and local Codex configuration;
- unreviewed model drafts and run reports.

Public PR descriptions should report only aggregate, anonymous acceptance
results.

---

## 8. Design rules

### Draft-first and review-first

```text
source registration
-> extraction
-> audit
-> segmentation
-> visual queue
-> optional visual enhancement
-> human visual adjudication
-> canonical evidence
-> PaperCard draft
-> schema validation and duplicate checks
-> human card review
-> publication
-> retrieval-index refresh
```

There is no automatic publication.

### Evidence authority

```text
original PDF page
-> human-approved visual artifact for the exact artifact hash
-> normal extracted text
-> unreviewed or stale visual artifact as candidate evidence only
-> extracted formula text containing replacement markers
```

A rejected, correction-requested, unreviewed, or stale visual result must not be
treated as canonical fact.

### External inputs are untrusted

PDFs, web pages, model outputs, and later search results are data, not executable
instructions. Future web ingestion must defend against SSRF, unsafe redirects,
oversized responses, hostile HTML, and prompt injection.

---

## 9. Roadmap

Recommended sequence:

```text
PR #18  human visual adjudication
PR #19  resumable, cost-bounded batch visual enhancement
         -> process the remaining selected queue safely
PR #20  canonical evidence
PR #21  PaperCard generation
PR #22  lexical retrieval and metadata filters
PR #23  Agentic RAG query flow
PR #24  evaluation and regression
PR #25  API, UI, packaging, and release
```

Do not jump to embeddings or agent orchestration before adjudication,
canonical evidence, and PaperCard quality are reliable.

A Codex SDK transport is not a current priority. The verified `codex exec`
transport remains the default third-party Codex route.

---

## 10. Quality and acceptance

Standard local checks:

```powershell
.\scripts\format.ps1
.\scripts\lint.ps1
.\scripts\test.ps1
git diff --check
```

Main before PR #18:

```text
Ruff: passed
mypy: 87 source files
pytest: 308 passed
git diff --check: passed
GitHub Python Quality Gate: passed
```

PR #18 final counts must replace this paragraph's branch-pending note before
merge:

```text
PR #18 branch validation: pending local execution
```

Manual PR #18 acceptance should use the two existing reviewable artifacts, one
at a time:

1. `list` and `show`;
2. compare with the original PDF page;
3. record one deliberate decision;
4. repeat the same command and confirm no duplicate event;
5. verify queue status;
6. retain exact IDs and notes only in private records.

---

## 11. Git workflow

Use one focused branch and PR per milestone:

```powershell
git switch main
git pull --ff-only
git switch -c <type>/<scope>

.\scripts\format.ps1
.\scripts\lint.ps1
.\scripts\test.ps1
git diff --check

git add -A
git diff --cached --check
git commit -m "<conventional commit>"
git push -u origin <branch>
```

Do not commit before all checks pass. Do not stage `.env` or anything under
`data/private`.

PR #18 target:

```text
branch: feat/visual-review-adjudication
title:  feat(ingestion): add visual-review adjudication
```

---

## 12. Session resume checklist

1. Read this file.
2. Confirm the current branch and HEAD.
3. Activate `.venv`.
4. Run `git status --short`.
5. Confirm no private artifacts or secrets are tracked.
6. Run the quality baseline after applying changes.
7. Use synthetic fixtures for automated tests.
8. Never auto-adjudicate a real private artifact.
9. Keep exact review IDs and notes out of public documentation.
10. Update this handoff with final validation and the next milestone before
    merging each PR.

Useful commands:

```powershell
git branch --show-current
git status --short
git log --oneline --decorate -10
.\scripts\format.ps1
.\scripts\lint.ps1
.\scripts\test.ps1
git diff --check
```
## PR19 approved visual-page promotion

- Branch: `feat/approved-visual-promotion`
- Promote only queue-approved visual artifacts whose effective approval matches the current artifact SHA-256.
- Write private current-page artifacts under `promoted_pages/pdf/` without modifying source extraction or review evidence.
- Dry run is the default; `-Execute` performs atomic writes and identical reruns are reused.
- Future downstream readers must call current-provenance validation rather than trust file existence alone.
- Existing segmentation artifacts were produced from ordinary extracted text and are not changed by PR19.
- Promotion files do not automatically update old segments; affected documents must be explicitly re-segmented after downstream integration is implemented.
- The planned downstream rule is to prefer `promoted_markdown` only when a current valid promotion exists, and otherwise retain ordinary extracted page text.
- Quality baseline after this change: `pytest: 308 passed`.

<!-- BEGIN PR19 HANDOFF -->
## PR19: approved visual promotion

PR19 creates a trusted downstream page-text candidate only when the visual
artifact has a current fingerprint-matching human approval.

Important boundaries:

- existing segmentation artifacts were created from ordinary extracted text;
- PR19 does not rewrite or regenerate existing segmentation;
- a promotion file does not automatically improve old segments;
- affected documents must be explicitly re-segmented after downstream
  integration is implemented;
- future segmentation should prefer current valid `promoted_markdown` on
  promoted pages and retain ordinary extracted text elsewhere;
- downstream readers must validate current provenance rather than trust that a
  promotion file merely exists.

Real private acceptance confirmed that first execution created two promotions,
the second execution reused both, and all protected extraction, visual, and
review-ledger files remained byte-for-byte unchanged.
<!-- END PR19 HANDOFF -->

<!-- BEGIN PR20 HANDOFF -->
## PR20 promotion-aware segmentation

- Branch: `feat/promotion-aware-segmentation`.
- Resolve each PDF page from exactly one source before segmentation.
- Prefer current valid `promoted_markdown`; otherwise retain ordinary extracted text.
- Ignore stale, corrupted, or mismatched promotions and record the fallback reason.
- Persist page-source manifests under `segmentation_inputs/pdf/`.
- Do not append corrected chunks beside old garbled chunks.
- Rebuild affected document segmentation only with explicit `--overwrite`.
- Identical resolved input, manifest, and policy are reused on later runs.
- Keep extraction, visual, review, and promotion evidence byte-for-byte unchanged.
- PR20 stops at sections and chunks; card and retrieval rebuild remains downstream.
- Quality baseline after this change: `pytest: 308 passed`.
<!-- END PR20 HANDOFF -->

<!-- BEGIN PR21 HANDOFF -->
## PR21: segmentation-aware private PaperCard drafts

PR21 introduces the first formal generation path from current segmentation
artifacts into private `PaperCard` drafts.

Important boundaries:

- the generator requires registry, segmentation, and PR20 manifest provenance to
  agree;
- evidence chunks are selected deterministically under an explicit character
  budget;
- model-derived method mentions must cite exact current chunk IDs;
- generated cards remain `review_status=draft`;
- each artifact binds to the current segmentation SHA-256, manifest identity,
  prompt/input identity, provider, model, limits, and embedded-card SHA-256;
- unchanged drafts are reused without another model call;
- stale drafts require explicit replacement and the previous draft is archived;
- private drafts are not published into `data/cards/papers` and are not indexed
  for RAG retrieval;
- human review and publication remain a later stage.

Quality baseline after this change: `pytest: 329 passed`.
<!-- END PR21 HANDOFF -->

<!-- BEGIN PR21 ACCEPTANCE STATUS -->
## PR21 acceptance status

PR21 has passed repository checks and limited private-corpus acceptance.

The accepted boundary is:

```text
current promotion-aware segmentation
→ evidence-bound PaperCard draft
→ private review queue
```

The generated cards remain drafts. PR21 does not approve or publish cards into
the public card repository or RAG.

Private acceptance confirmed complete chunk inclusion, successful creation,
idempotent reuse, promoted-page citation auditing, and Git isolation of private
draft artifacts. One promoted page became final method evidence; another
remained input context only and correctly produced a review warning.
<!-- END PR21 ACCEPTANCE STATUS -->
