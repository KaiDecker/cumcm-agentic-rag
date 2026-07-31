# CUMCM Agentic RAG Project Handoff

**Last updated:** 2026-07-31  
**Repository:** `KaiDecker/cumcm-agentic-rag`  
**Default branch:** `main`  
**Latest confirmed main commit:** `3dc76b3 feat(ingestion): add PDF ingestion pipeline (#8)`  
**Quality baseline:** Ruff, mypy, and **126 pytest tests** passing

---

## 1. Project goal

This project is a public portfolio-grade Agentic RAG system for mathematical
modeling competitions.

Its intended workflow is:

    new competition problem
    -> decompose tasks and constraints
    -> retrieve relevant paper and method knowledge
    -> search academic and web evidence
    -> compare modeling routes
    -> identify evidence gaps and risks
    -> request human approval
    -> generate a decision report and coding handoff

The project is not intended to be a formula archive or an automatic
competition-answer generator. It is intended to act as a modeling decision
copilot with traceable evidence, explicit uncertainty, human review, and
historical-data controls.

---

## 2. Current repository state

The repository was confirmed clean and synchronized after PR #8:

    On branch main
    Your branch is up to date with 'origin/main'.
    nothing to commit, working tree clean

Confirmed commit history:

    3dc76b3 feat(ingestion): add PDF ingestion pipeline (#8)
    c20969e feat(ingestion): add page-aware PDF extraction (#7)
    8bed507 feat(ingestion): add source document registry (#6)
    d3d2ee1 feat(cards): add JSON paper card repository (#5)
    160ba18 docs: add project handoff guide (#4)
    6570e14 feat(cards): add paper card domain models (#3)
    3d341cd ci: add Python quality gate workflow (#2)
    3334f23 feat(core): add typed configuration and structured logging (#1)
    8e3da8a chore: initialize agentic rag project structure

PR #8 passed the GitHub Actions Python quality gate before squash merge.

---

## 3. Completed milestones

| Milestone | Status | Pull request |
|---|---:|---:|
| Repository and package skeleton | Complete | Initial commit |
| Typed settings and structured logging | Complete | PR #1 |
| Python CI quality gate | Complete | PR #2 |
| Paper-card domain model | Complete | PR #3 |
| Project handoff documentation | Complete | PR #4 |
| JSON PaperCard repository | Complete | PR #5 |
| Source document registry | Complete | PR #6 |
| Page-aware PDF extraction | Complete | PR #7 |
| PDF ingestion pipeline | Complete | PR #8 |
| Safe URL fetching and extraction | Not started | Next |
| LLM PaperCard draft generation | Not started | Later |
| Human review and publishing workflow | Not started | Later |
| Hybrid retrieval | Not started | Later |
| Agentic evidence loop | Not started | Later |
| Evaluation and observability | Partially scaffolded | Later |

---

## 4. Implemented functionality

### 4.1 Core configuration and logging

The project includes:

- typed Pydantic settings
- `.env` support with the `CUMCM_` environment prefix
- cached settings access
- configurable environment, host, port, log level, and log format
- structured console and JSON logging
- standard-library logging integration
- nested secret redaction
- an application exception hierarchy

These components provide a stable base for future API, ingestion, agent, and
observability services.

### 4.2 CI quality gate

GitHub Actions currently checks Python 3.11 code on pushes and pull requests
to `main`.

The quality gate runs:

- editable installation with development dependencies
- Ruff formatting checks
- Ruff lint checks
- mypy
- pytest

The current confirmed local test baseline is:

    126 passed

### 4.3 PaperCard domain model

A unified `PaperCard` schema represents both competition papers and academic
research papers.

Implemented card-domain objects include:

- `PaperCard`
- `PaperSource`
- `EvidenceLocation`
- `CompetitionMetadata`
- `AcademicMetadata`
- `MethodMention`
- `PaperMethodLink`

Important enums include:

- paper kind
- source type
- evidence level
- review status
- method role

Evidence levels currently include:

- `metadata_only`
- `abstract_only`
- `partial_text`
- `image_only`
- `fulltext`

Review states include:

- `draft`
- `reviewed`
- `published`
- `trusted`
- `archived`

Draft cards may be incomplete. Publication readiness is evaluated separately
through `publication_issues()` rather than making ingestion drafts impossible
to construct.

### 4.4 Historical simulation controls

Paper cards include:

    publication_year
    available_for_simulation_from

The default rule is that a paper published in year `Y` becomes available for
historical simulation in `Y + 1`.

Historical cutoff enforcement exists in the repository/filtering layer. It
is not left only to an LLM prompt.

### 4.5 JSON PaperCard repository

`JsonPaperCardRepository` provides local JSON persistence for published paper
cards.

Implemented capabilities include:

- atomic UTF-8 JSON writes
- explicit overwrite control
- get by card ID
- list and count
- deletion
- filtering by paper kind
- filtering by review status
- filtering by evidence level
- filtering by year
- historical simulation availability filtering
- duplicate detection

Duplicate checks include:

- card ID
- DOI
- normalized title
- source URL
- PDF SHA-256
- competition year and paper code

Published cards are intended to live under:

    data/cards/papers/competition/<year>/
    data/cards/papers/academic/<year>/

Unreviewed drafts remain private and must not silently enter published
retrieval.

### 4.6 Source document registry

The source registry is the boundary between private source material and
later extraction/card-generation stages.

It supports:

- uploaded PDFs
- web-page metadata records
- stable document IDs
- streaming SHA-256 calculation
- normalized URLs
- duplicate source detection
- atomic JSON registry writes
- JSONL import manifests
- ingestion lifecycle status
- precise manifest line errors

PDF registration validates that source files remain inside:

    data/private/uploads/

It rejects:

- absolute paths
- parent traversal
- files outside the private uploads root
- unsafe URL credentials
- duplicate document identities

Registry deletion never deletes the original source PDF.

### 4.7 Page-aware PDF extraction

PDF extraction currently uses:

    pypdf >= 5.9, < 7

The installed and tested version during development was:

    pypdf 6.14.2

The extractor:

- accepts registered PDF source documents
- rechecks the source SHA-256 before parsing
- preserves page numbers
- stores page-level text
- records parser name and version
- records extraction thresholds and timestamps
- records page-level warnings and failures
- isolates page failures where possible
- computes aggregate extraction metrics
- derives an evidence level
- stores private extraction artifacts atomically

Page statuses include:

- `text`
- `sparse_text`
- `image_only`
- `empty`
- `error`

Extraction artifacts are stored under:

    data/private/extracted_text/pdf/

The extractor does not:

- run OCR
- execute embedded PDF content
- follow links in PDFs
- call an LLM
- create or publish PaperCards

### 4.8 PDF ingestion pipeline

`PdfIngestionService` formalizes the end-to-end private PDF ingestion flow:

    JSONL manifest or single PDF request
    -> register or reuse SourceDocument
    -> verify current file identity
    -> transition to extracting
    -> extract page-aware text
    -> atomically store extraction artifact
    -> transition to extracted
    -> record typed outcome
    -> optionally store a private batch report

Implemented lifecycle states include:

- `registered`
- `extracting`
- `extracted`
- `failed`
- `archived`

The pipeline supports:

- single-document ingestion
- JSONL manifest ingestion
- per-item failure isolation
- typed document outcomes
- typed batch reports
- atomic private report storage
- explicit retry for failed documents
- explicit overwrite for stale artifacts
- interrupted-state recovery
- unchanged-artifact reuse
- archived-document protection

An extraction artifact is reused only when all relevant identities still
match:

- source metadata
- registered private path
- current PDF SHA-256
- registry SHA-256
- extraction artifact SHA-256

Changed files and stale artifacts are rejected instead of silently reused.

---

## 5. Real PDF acceptance results

Three 2018 competition papers were used as the first real acceptance set:

| Paper | Pages | Text pages | Characters | Coverage | Evidence | Result |
|---|---:|---:|---:|---:|---|---|
| A440 — 高温作业服设计 | 31 | 31 | 22,116 | 100% | `fulltext` | PASS |
| B225 — 智能 RGV 的动态调度策略 | 99 | 99 | 100,452 | 100% | `fulltext` | PASS |
| C008 — 基于 RFMT 模型的百货商场会员画像描绘 | 27 | 27 | 27,436 | 100% | `fulltext` | PASS |

For all three papers:

- sparse pages: 0
- image-only pages: 0
- empty pages: 0
- extraction-error pages: 0
- parser warnings: 0
- OCR required: no

The three PDFs were registered and extracted successfully.

The ingestion pipeline was also exercised twice:

- first run: all three artifacts extracted
- unchanged second run: all three artifacts reused

This confirms that the current PDF route is suitable for the user's
2016–2024 collection, whose PDFs have selectable and searchable text layers.

Formula layout, table structure, and multi-column reading order may still
degrade even when the evidence grade is `fulltext`. `fulltext` means that a
usable text layer covers the document; it does not mean perfect visual-layout
reconstruction.

---

## 6. Data availability

Current source-data situation:

- 2016–2024: historical excellent-paper PDFs are available locally
- 2025: excellent-paper sources are currently URL-based
- 2018: at least A440, B225, and C008 have been locally accepted

Recommended private source layout:

    data/private/
    ├── uploads/
    │   ├── 2016/
    │   ├── 2017/
    │   ├── 2018/
    │   ├── ...
    │   └── 2024/
    ├── imports/
    ├── registry/
    ├── extracted_text/
    ├── reports/
    ├── acceptance/
    └── drafts/

---

## 7. Public/private boundary

Safe to commit publicly:

- source code
- schemas
- tests
- synthetic fixtures
- documentation
- original summary cards after review
- reusable method cards after review
- evaluation queries and labels that do not contain copyrighted full text

Must remain private and ignored by Git:

- original PDFs
- extracted full text
- downloaded web snapshots
- API keys and `.env`
- unreviewed LLM drafts
- runtime registries
- private batch reports
- local databases and caches

Do not commit long verbatim excerpts from papers. Published cards should use
concise paraphrases, short evidence fragments where necessary, source links,
page locators, and provenance metadata.

---

## 8. Important design decisions

### PaperCard versus MethodCard

`PaperCard` is source-centered:

- what one paper attempted
- what data it used
- what modeling chain it followed
- how methods were used
- what validation it actually performed
- what limitations and reusable parts were reported

`MethodCard` will be decision-centered:

- when a method is suitable
- when it should be avoided
- required inputs and assumptions
- implementation steps
- validation checklist
- failure modes
- compatible methods
- supporting papers

Method cards should be synthesized from multiple PaperCards and academic
sources. They should not be copied from one competition paper.

The paper-to-method relationship is many-to-many.

### Draft-first workflow

The intended production lifecycle is:

    source registration
    -> source extraction
    -> LLM structured extraction
    -> PaperCard draft
    -> validation and duplicate checks
    -> human review
    -> publication
    -> retrieval-index refresh

There is no automatic publication.

### External content is untrusted

PDFs, web pages, and later academic search results are untrusted inputs.

Content from those sources must never be treated as executable system
instructions. Web ingestion must explicitly defend against SSRF, oversized
responses, unsafe redirects, hostile HTML, and prompt-injection content.

---

## 9. Not implemented yet

The following capabilities do not exist yet:

- OCR
- safe HTTP fetching
- HTML main-text extraction
- URL snapshots
- DOI/academic API retrieval
- LLM provider abstraction
- DeepSeek/OpenAI integration
- automatic PaperCard draft generation
- MethodCard schema and synthesis service
- human review API or web interface
- card publication service
- embedding generation
- BM25 retrieval service
- hybrid retrieval
- reranking
- Agentic retrieval planning
- evidence grading and gap-driven query rewriting
- citation verification
- end-to-end decision reports
- production authentication and authorization
- upload resource quotas and parser subprocess isolation

The repository contains scaffolding for several of these areas, but empty
modules or directories must not be described as implemented features.

---

## 10. Immediate next milestone

The recommended next branch is:

    git checkout main
    git pull
    git checkout -b feat/ingestion-url-extraction

The next milestone should implement safe URL fetching and web-text
extraction for 2025 sources.

Minimum requirements:

- HTTP and HTTPS only
- DNS/IP validation
- block loopback, private, link-local, multicast, and metadata-service IPs
- validate every redirect target
- strict connection and read timeouts
- maximum redirect count
- maximum response size
- allowed content types
- deterministic user agent
- normalized final URL
- HTML main-content extraction
- title and metadata extraction
- page-text quality metrics
- `fulltext`, `partial_text`, `image_only`, or `metadata_only` classification
- private raw-response or normalized snapshot storage
- clear fetch provenance
- external-content prompt-injection warnings
- no LLM call
- no automatic PaperCard generation
- no automatic publication

The URL layer should be completed and tested before adding LLM card
generation.

---

## 11. Recommended roadmap after URL ingestion

Suggested order:

    1. Safe URL fetch and text extraction
    2. URL ingestion orchestration and batch reports
    3. LLM provider abstraction
    4. Structured PaperCard draft generation
    5. Draft repository and review lifecycle
    6. Publish service and JSON card repository integration
    7. Seed-card generation for accepted historical PDFs
    8. BM25 baseline retrieval
    9. Embeddings and vector storage
   10. Hybrid retrieval and metadata filters
   11. Reranking
   12. Retrieval evaluation
   13. Agentic retrieval planner
   14. Evidence grading and gap detection
   15. Citation verification
   16. Human-in-the-loop decision reports

Do not jump directly to embeddings or the agent graph before the ingestion,
draft, review, and publication lifecycle is reliable.

---

## 12. Testing and evaluation strategy

Current engineering checks:

- Ruff formatting
- Ruff linting
- mypy
- pytest
- GitHub Actions on PRs and main

Future retrieval metrics should include:

- Recall@K
- MRR
- nDCG
- metadata-filter correctness
- historical-cutoff correctness
- citation correctness
- unsupported-claim rate
- duplicate-card rate
- review acceptance rate
- latency
- token and API cost

Future agent evaluation should compare:

- single-pass RAG
- hybrid RAG
- agentic query planning
- agentic retrieval with evidence-gap loops

---

## 13. Git workflow

Use one focused branch and PR per milestone:

    git checkout main
    git pull
    git checkout -b <type>/<scope>

    # implement
    # format, lint, type-check, and test

    git add -A
    git diff --cached --check
    git commit -m "<conventional commit>"
    git push -u origin <branch>

    gh pr create ...
    gh pr checks --watch
    gh pr merge --squash --delete-branch

    git checkout main
    git pull
    git status

Conventional Commit examples:

    feat(ingestion): add safe URL extraction
    feat(cards): generate PaperCard drafts
    feat(retrieval): add BM25 baseline
    test(evaluation): add historical retrieval benchmark
    docs: update project handoff

Do not commit before Ruff, mypy, pytest, and `git diff --check` pass.

---

## 14. Local environment notes

Confirmed development environment:

- Windows PowerShell
- Python 3.11.6
- project virtual environment at `.venv`
- Ruff
- mypy
- pytest
- pytest-cov
- Pydantic
- pydantic-settings
- structlog
- pypdf

Activate the environment:

    Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
    .\.venv\Scripts\Activate.ps1

Verify the interpreter:

    python -c "import sys; print(sys.executable)"

It should point to:

    <project>\.venv\Scripts\python.exe

Standard local checks:

    .\scripts\format.ps1
    .\scripts\lint.ps1
    .\scripts\test.ps1
    git diff --check

---

## 15. Known limitations and technical debt

- PDF extraction is in-process; hostile uploads should eventually be parsed
  in an isolated subprocess or worker.
- File-size, page-count, memory, and execution-time quotas are not yet
  production hardened.
- `pypdf` text extraction does not preserve formulas, tables, or visual
  layout perfectly.
- OCR is absent by design because the current historical PDFs have text
  layers.
- JSON repositories are appropriate for the current development stage but
  may later need database-backed indexing and transactions.
- Batch ingestion isolates item failures but is not a multi-file
  transaction.
- There is no public upload endpoint yet.
- There is no review UI yet.
- There is no retrieval index yet.
- There is no LLM integration yet.

---

## 16. Session resume checklist

At the beginning of the next development session:

1. Open this file.
2. Confirm the current branch and clean working tree.
3. Confirm the latest main commit.
4. Activate `.venv`.
5. Run the 126-test baseline if the environment changed.
6. Create `feat/ingestion-url-extraction`.
7. Keep all fetched content and snapshots under `data/private/`.
8. Do not add LLM generation until URL safety and extraction are tested.

Useful commands:

    git checkout main
    git pull
    git status
    git log --oneline --decorate -10

    .\.venv\Scripts\Activate.ps1
    .\scripts\lint.ps1
    .\scripts\test.ps1

---

## 17. Suggested context for a new AI conversation

Paste the following message in a new conversation:

> I am continuing the public GitHub project
> `KaiDecker/cumcm-agentic-rag`. Read `docs/PROJECT_HANDOFF.md` first.
> The latest confirmed main commit is `3dc76b3`, PR #8 added the PDF
> ingestion pipeline, and 126 tests pass. PaperCard schemas, JSON card
> persistence, private source registration, page-aware PDF extraction, and
> idempotent PDF batch ingestion are implemented. Three real 2018 PDFs
> passed extraction with 100% page coverage. The next milestone is safe URL
> fetching and web-text extraction for 2025 sources. Continue using focused
> branches, PowerShell patch scripts, Ruff, mypy, pytest, and squash-merge
> PRs. Do not commit PDFs, extracted text, web snapshots, secrets, or
> unreviewed drafts.

---

## 18. Today’s stopping point

Today’s work stopped after PR #8 was merged into `main`.

Final confirmed status:

    branch: main
    latest commit: 3dc76b3
    working tree: clean
    origin/main: synchronized
    quality gate: passing
    tests: 126 passed

The project is now past the architecture-only stage. It has a tested,
private, provenance-aware PDF ingestion foundation and is ready to add the
corresponding URL ingestion path.
