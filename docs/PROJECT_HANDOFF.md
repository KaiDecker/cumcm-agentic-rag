# CUMCM Agentic RAG Project Handoff

**Last updated:** 2026-08-02
**Repository:** `KaiDecker/cumcm-agentic-rag`
**Default branch:** `main`
**Latest confirmed main commit:** `92e9b33 feat(ingestion): add PDF manifest workflow (#12)`
**Confirmed main quality baseline:** Ruff, mypy, and **179 pytest tests** passing
**Current development branch:** `feat/visual-review-queue`
**Current branch quality baseline:** Ruff and mypy passing, **189 pytest tests** passing
**Current accepted private corpus:** **108 PDFs from 2018–2024**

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

PR #11 was squash-merged into `main`, and the repository was confirmed clean
before the current branch was created:

    On branch main
    Your branch is up to date with 'origin/main'.
    nothing to commit, working tree clean

Confirmed main commit history:

    92e9b33 feat(ingestion): add PDF manifest workflow (#12)
    65a8b6d feat(ingestion): add paper structure segmentation (#11)
    226e209 feat(ingestion): add PDF corpus audit workflow (#10)
    4b03e23 docs: update project handoff after PDF pipeline (#9)
    3dc76b3 feat(ingestion): add PDF ingestion pipeline (#8)
    c20969e feat(ingestion): add page-aware PDF extraction (#7)
    8bed507 feat(ingestion): add source document registry (#6)
    d3d2ee1 feat(cards): add JSON paper card repository (#5)
    160ba18 docs: add project handoff guide (#4)
    6570e14 feat(cards): add paper card domain models (#3)
    3d341cd ci: add Python quality gate workflow (#2)
    3334f23 feat(core): add typed configuration and structured logging (#1)
    8e3da8a chore: initialize agentic rag project structure

PR #12 was squash-merged into `main` at `92e9b33`. The current branch is:

    feat/visual-review-queue

This branch implements PR #13 as a deterministic private page-review queue.
It does not render pages, run OCR, or call an LLM.

Current branch quality and private-corpus acceptance results:

    Ruff format: passed
    Ruff lint: passed
    mypy: passed for 63 source files
    pytest: 189 passed
    git diff --check: passed
    selected documents: 108
    active queue candidates: 134
    queue documents: 33
    first run: 134 added
    unchanged second run: 134 reused
    duplicate queue item IDs: 0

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
| PDF corpus audit | Complete | PR #10 |
| Paper structure segmentation and evidence chunks | Complete | PR #11 |
| Convention-based PDF manifest workflow | Complete | PR #12 |
| 2018–2024 private corpus acceptance | Complete | PR #12 acceptance |
| Visual review queue | Implemented and locally accepted; awaiting merge | PR #13 |
| LLM provider abstraction | Not started | Planned PR #14 |
| OpenAI multimodal page enhancement | Not started | Planned PR #15 |
| LLM PaperCard draft generation | Not started | Later |
| Human review and publishing workflow | Not started | Later |
| Hybrid retrieval | Not started | Later |
| Agentic evidence loop | Not started | Later |
| Evaluation and observability | Partially scaffolded | Later |

---

## 3.1 Current scope decision

The currently accepted private corpus contains **108 selectable-text PDFs from
2018 through 2024**.

The present scope is:

- 2018–2024: organized, manifested, registered, extracted, audited, reviewed,
  and segmented;
- 2016–2017: not yet included in the accepted manifest;
- 2025: award-paper pages are image-based and remain deferred from the initial
  corpus.

URL fetching and general web extraction remain deferred. Full-corpus OCR is
also deferred because most historical PDFs already have usable text layers.

Some pages are image-heavy, formula-heavy, code screenshots, or intentionally
blank. These pages remain linked to their original PDF page numbers. A future
visual-enhancement workflow will process only flagged pages with OCR or a
multimodal model rather than reprocessing every page in every paper.

The original PDF page remains authoritative for exact mathematical notation,
tables, diagrams, and code shown as images.

---

## 4. Implemented functionality

### 4.1 Core configuration and logging

The project includes:

- typed Pydantic settings;
- `.env` support with the `CUMCM_` environment prefix;
- cached settings access;
- configurable environment, host, port, log level, and log format;
- structured console and JSON logging;
- standard-library logging integration;
- nested secret redaction;
- an application exception hierarchy.

These components provide a stable base for future API, ingestion, agent, and
observability services.

### 4.2 CI quality gate

GitHub Actions checks Python 3.11 code on pushes and pull requests to `main`.

The quality gate runs:

- editable installation with development dependencies;
- Ruff formatting checks;
- Ruff lint checks;
- mypy;
- pytest.

Confirmed test baselines:

    main after PR #11: 165 passed
    current PR #12 branch: 179 passed

### 4.3 PaperCard domain model

A unified `PaperCard` schema represents both competition papers and academic
research papers.

Implemented card-domain objects include:

- `PaperCard`;
- `PaperSource`;
- `EvidenceLocation`;
- `CompetitionMetadata`;
- `AcademicMetadata`;
- `MethodMention`;
- `PaperMethodLink`.

Important enums include:

- paper kind;
- source type;
- evidence level;
- review status;
- method role.

Evidence levels currently include:

- `metadata_only`;
- `abstract_only`;
- `partial_text`;
- `image_only`;
- `fulltext`.

Review states include:

- `draft`;
- `reviewed`;
- `published`;
- `trusted`;
- `archived`.

Draft cards may be incomplete. Publication readiness is evaluated separately
through `publication_issues()` rather than making ingestion drafts impossible
to construct.

### 4.4 Historical simulation controls

Paper cards include:

    publication_year
    available_for_simulation_from

The default rule is that a paper published in year `Y` becomes available for
historical simulation in `Y + 1`.

Historical cutoff enforcement exists in the repository and filtering layer. It
is not left only to an LLM prompt.

### 4.5 JSON PaperCard repository

`JsonPaperCardRepository` provides local JSON persistence for published paper
cards.

Implemented capabilities include:

- atomic UTF-8 JSON writes;
- explicit overwrite control;
- get by card ID;
- list and count;
- deletion;
- filtering by paper kind;
- filtering by review status;
- filtering by evidence level;
- filtering by year;
- historical simulation availability filtering;
- duplicate detection.

Duplicate checks include:

- card ID;
- DOI;
- normalized title;
- source URL;
- PDF SHA-256;
- competition year and paper code.

Published cards are intended to live under:

    data/cards/papers/competition/<year>/
    data/cards/papers/academic/<year>/

Unreviewed drafts remain private and must not silently enter published
retrieval.

### 4.6 Source document registry

The source registry is the boundary between private source material and later
extraction and card-generation stages.

It supports:

- uploaded PDFs;
- web-page metadata records;
- stable document IDs;
- streaming SHA-256 calculation;
- normalized URLs;
- duplicate source detection;
- atomic JSON registry writes;
- JSONL import manifests;
- ingestion lifecycle status;
- precise manifest line errors.

PDF registration validates that source files remain inside:

    data/private/uploads/

It rejects:

- absolute paths;
- parent traversal;
- files outside the private uploads root;
- unsafe URL credentials;
- duplicate document identities.

Registry deletion never deletes the original source PDF.

### 4.7 Page-aware PDF extraction

PDF extraction currently uses:

    pypdf >= 5.9, < 7

The installed and tested version during development was:

    pypdf 6.14.2

The extractor:

- accepts registered PDF source documents;
- rechecks the source SHA-256 before parsing;
- preserves page numbers;
- stores page-level text;
- records parser name and version;
- records extraction thresholds and timestamps;
- records page-level warnings and failures;
- isolates page failures where possible;
- computes aggregate extraction metrics;
- derives an evidence level;
- stores private extraction artifacts atomically.

Page statuses include:

- `text`;
- `sparse_text`;
- `image_only`;
- `empty`;
- `error`.

Extraction artifacts are stored under:

    data/private/extracted_text/pdf/

PR #12 adds defensive handling for malformed PDF text mappings. Isolated
Unicode surrogate code points returned by the parser are replaced with the
Unicode replacement marker `U+FFFD` before schema validation. The extractor
records:

- the replacement count in page-level warnings;
- the number of affected pages in document-level warnings;
- the original PDF hash and page provenance.

This behavior prevents malformed formula-font mappings from failing the whole
document. It does not claim to recover the original mathematical symbol.

The extractor does not:

- run OCR;
- execute embedded PDF content;
- follow links in PDFs;
- call an LLM;
- create or publish PaperCards.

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

- `registered`;
- `extracting`;
- `extracted`;
- `failed`;
- `archived`.

The pipeline supports:

- single-document ingestion;
- JSONL manifest ingestion;
- per-item failure isolation;
- typed document outcomes;
- typed batch reports;
- atomic private report storage;
- explicit retry for failed documents;
- explicit overwrite for stale artifacts;
- interrupted-state recovery;
- unchanged-artifact reuse;
- archived-document protection.

An extraction artifact is reused only when all relevant identities still
match:

- source metadata;
- registered private path;
- current PDF SHA-256;
- registry SHA-256;
- extraction artifact SHA-256.

Changed files and stale artifacts are rejected instead of silently reused.

### 4.9 PDF corpus audit

`PdfCorpusAuditService` inspects the private PDF corpus without changing source
files, registry records, or extraction artifacts.

It compares:

- PDFs physically present under `data/private/uploads/`;
- uploaded-PDF registry records;
- page-aware extraction artifacts.

The audit detects unregistered files, missing sources, changed hashes or sizes,
missing or corrupted extraction artifacts, stale extraction hashes, duplicate
file bytes, text-quality warnings, and papers outside the target year range.

Each registered PDF is classified as `ready`, `review`, or `blocked`. Reports
are written privately as validated JSON and UTF-8 CSV under:

    data/private/corpus_audits/pdf/

The Windows wrapper is:

    .\scripts\audit_pdf_corpus.ps1

The audit does not parse PDFs again, run OCR, call an LLM, or publish cards.

### 4.10 Paper structure segmentation

`PaperStructureSegmenter` converts page-aware PDF extraction artifacts into
structural sections and retrieval-ready evidence chunks without calling an
LLM.

It provides:

- deterministic recognition of common mathematical-modeling headings;
- canonical section categories with inheritance and safe fallback behavior;
- conservative page-number and repeated-margin cleanup;
- paragraph reconstruction from visually wrapped PDF lines;
- section-bounded character chunking with explicit overlap;
- page-scoped fragments inside every chunk;
- stable section and chunk IDs and content SHA-256 digests;
- source-extraction hashing for stale-artifact detection;
- atomic private JSON persistence and idempotent batch CLI behavior.

Artifacts are stored privately under:

    data/private/segmented_text/pdf/

The Windows wrapper is:

    .\scripts\segment_pdf_corpus.ps1

The segmenter does not summarize content, repair formulas or tables, publish
cards, build indexes, or call an LLM. Uncertain structure falls back without
discarding the underlying text.

### 4.11 Convention-based PDF manifest workflow

PR #12 adds a deterministic workflow for generating ingestion manifests from
the private upload tree.

Expected source layout:

    data/private/uploads/<year>/<problem>/(<paper_code>)<title>.pdf

Example:

    data/private/uploads/2021/D/(D029)确定汽车装配顺序问题的算法.pdf

The workflow:

- scans a selected year range;
- preserves the complete original filename and Chinese title;
- extracts `publication_year`, `problem_code`, `paper_code`, and `title_hint`;
- validates the year and problem directory;
- validates that the paper-code prefix matches the problem directory;
- rejects duplicate document identities;
- rejects duplicate PDF bytes;
- emits a stable UTF-8 JSONL manifest;
- refuses to overwrite an existing manifest unless explicitly requested;
- supports safe same-content path reconciliation for previously registered
  documents;
- reuses unchanged extraction artifacts.

Private manifest output:

    data/private/manifests/pdf-corpus-2018-2024.jsonl

Windows wrappers:

    .\scripts\generate_pdf_manifest.ps1
    .\scripts\ingest_pdf_manifest.ps1

---

### 4.12 Deterministic visual-review queue

PR #13 adds a private page-level queue for later OCR or multimodal processing.
It scans registered PDF extraction artifacts and records pages classified as
`sparse_text`, `image_only`, `empty`, or `error`, plus pages with invalid
Unicode surrogate replacement warnings.

The queue is written atomically as:

    data/private/visual_review/pdf/queue.jsonl
    data/private/visual_review/pdf/queue.csv

Queue identity is stable by document ID and page number. Repeated generation
preserves unchanged processing statuses, resets changed extraction evidence to
`pending`, marks disappeared issues as `resolved`, and leaves unselected
documents unchanged during selective runs. Empty pages are recorded as
`skipped` so later paid APIs do not process them.

The queue stores source and extraction SHA-256 hashes, but it does not render
pages, run OCR, call an LLM, or modify original extraction artifacts.

---
## 5. Real PDF acceptance results

### 5.1 Initial three-paper acceptance set

Three 2018 competition papers were used as the first real acceptance set:

| Paper | Pages | Text pages | Characters | Coverage | Evidence | Result |
|---|---:|---:|---:|---:|---|---|
| A440 — 高温作业服设计 | 31 | 31 | 22,116 | 100% | `fulltext` | PASS |
| B225 — 智能 RGV 的动态调度策略 | 99 | 99 | 100,452 | 100% | `fulltext` | PASS |
| C008 — 基于 RFMT 模型的百货商场会员画像描绘 | 27 | 27 | 27,436 | 100% | `fulltext` | PASS |

For all three papers:

- sparse pages: 0;
- image-only pages: 0;
- empty pages: 0;
- extraction-error pages: 0;
- parser warnings: 0;
- OCR required: no.

The ingestion pipeline was exercised twice:

- first run: all three artifacts extracted;
- unchanged second run: all three artifacts reused.

The same documents were segmented with the default policy:

| Document | Sections | Evidence chunks |
|---|---:|---:|
| `document_2018_a440` | 60 | 65 |
| `document_2018_b225` | 55 | 98 |
| `document_2018_c008` | 43 | 50 |

All chunks retain page-scoped fragments and can be traced back to the source
PDF. Counts are diagnostics rather than fixed quality targets.

### 5.2 Full 2018–2024 corpus acceptance

The private upload tree currently contains:

| Year | PDFs |
|---:|---:|
| 2018 | 14 |
| 2019 | 17 |
| 2020 | 18 |
| 2021 | 17 |
| 2022 | 13 |
| 2023 | 14 |
| 2024 | 15 |
| **Total** | **108** |

Manifest generation result:

    Scanned PDFs: 108
    Selected PDFs: 108
    Valid candidates: 108
    Validation issues: 0
    Manifest records: 108

A duplicate-content conflict between the original A229 and A401 files was
correctly detected. The incorrect A229 copy was removed and replaced with the
correct source PDF. The final manifest contains distinct A229 and A401 records
and no duplicate year and paper-code identities.

Initial full-corpus ingestion result:

    Total: 108
    Extracted: 100
    Reused: 3
    Failed: 5

The five failures were caused by isolated Unicode surrogate code points in
formula-heavy pages. After adding traceable Unicode sanitization, the retry
result was:

    Total: 108
    Extracted: 5
    Reused: 103
    Failed: 0

Final extraction state:

    Uploaded PDFs: 108
    Registered PDFs: 108
    Extraction artifacts: 108
    Unregistered PDFs: 0
    Failed documents: 0

Corpus audit result:

    75 ready
    33 review
    0 blocked

The 33 review records were manually inspected. Sparse pages were primarily:

- image pages;
- code screenshots;
- formula-heavy pages;
- diagrams or tables;
- intentionally blank pages.

No reviewed document was rejected from the current corpus.

Five documents contain traceable Unicode replacement warnings:

| Document | Affected pages | Replacement characters | Observed cause |
|---|---:|---:|---|
| `document_2022_b030` | 1 | 3 | Formula-font mapping |
| `document_2022_d034` | 1 | 8 | Formula-font mapping |
| `document_2023_b477` | 19 | 887 | Formula-heavy pages |
| `document_2024_b159` | 21 | 2,311 | Formula-heavy pages |
| `document_2024_c038` | 19 | 2,271 | Formula-heavy pages |

The affected original PDF pages were visually inspected. The dominant cause
was mathematical notation encoded with PDF font mappings that `pypdf` could
not represent as valid Unicode. These documents remain accepted because the
surrounding prose and original PDF pages are available. Extracted text from
these pages must not be treated as an exact transcription of formulas.

Full-corpus segmentation result:

    Selected: 108
    Created: 105
    Reused: 3
    Failed: 0

The current private corpus therefore has 108 registered source PDFs, 108
page-aware extraction artifacts, and 108 deterministic segmentation artifacts.

---

### 5.3 Visual-review queue acceptance

The deterministic visual-review queue was generated from all 108 accepted PDF
extraction artifacts.

First run:

    Selected documents: 108
    Active candidates: 134
    Queue items: 134
    Merge: 134 added, 0 refreshed, 0 reused, 0 resolved

Unchanged second run:

    Selected documents: 108
    Active candidates: 134
    Queue items: 134
    Merge: 0 added, 0 refreshed, 134 reused, 0 resolved

Queue validation:

| Metric | Result |
|---|---:|
| Documents with queue items | 33 |
| Unique queue item IDs | 134 |
| Duplicate queue item IDs | 0 |
| `pending` items | 134 |
| `sparse_text` issue records | 73 |
| `invalid_unicode` issue records | 61 |

The current corpus produced no `image_only`, `empty`, or extraction-error queue
items. Those issue types remain supported for later PDFs. All generated queue
artifacts remain private under `data/private/visual_review/pdf/` and are not
tracked by Git.

---
## 6. Data availability

Current source-data situation:

- 2018–2024: 108 historical excellent-paper PDFs are organized and accepted;
- 2016–2017: not yet included in the current accepted corpus;
- 2025: award-paper pages are image-based and deferred.

Current private source layout:

    data/private/
    ├── uploads/
    │   ├── 2018/
    │   │   ├── A/
    │   │   ├── B/
    │   │   ├── C/
    │   │   └── D/
    │   ├── ...
    │   └── 2024/
    ├── manifests/
    ├── registry/
    ├── extracted_text/
    ├── segmented_text/
    ├── reports/
    ├── corpus_audits/
    ├── acceptance/
    ├── visual_review/
    ├── visual_enhancements/
    └── drafts/

The `visual_review/` directory is now used by the deterministic PR #13 queue.
The `visual_enhancements/` directory remains a planned private location for
later OCR or multimodal-derived evidence.

---

## 7. Public/private boundary

Safe to commit publicly:

- source code;
- schemas;
- tests;
- synthetic fixtures;
- documentation;
- original summary cards after review;
- reusable method cards after review;
- evaluation queries and labels that do not contain copyrighted full text.

Must remain private and ignored by Git:

- original PDFs;
- generated manifests containing private filenames;
- extracted full text;
- private segmentation artifacts and evidence chunks;
- corpus-audit reports;
- visual-review queues;
- rendered page images;
- multimodal enhancement results before review;
- downloaded web snapshots;
- API keys and `.env`;
- unreviewed LLM drafts;
- runtime registries;
- private batch reports;
- local databases and caches.

Do not commit long verbatim excerpts from papers. Published cards should use
concise paraphrases, short evidence fragments where necessary, source links,
page locators, and provenance metadata.

---

## 8. Important design decisions

### PaperCard versus MethodCard

`PaperCard` is source-centered:

- what one paper attempted;
- what data it used;
- what modeling chain it followed;
- how methods were used;
- what validation it actually performed;
- what limitations and reusable parts were reported.

`MethodCard` will be decision-centered:

- when a method is suitable;
- when it should be avoided;
- required inputs and assumptions;
- implementation steps;
- validation checklist;
- failure modes;
- compatible methods;
- supporting papers.

Method cards should be synthesized from multiple PaperCards and academic
sources. They should not be copied from one competition paper.

The paper-to-method relationship is many-to-many.

### Draft-first workflow

The intended production lifecycle is:

    source registration
    -> source extraction
    -> corpus audit
    -> deterministic paper segmentation
    -> visual-review queue generation
    -> optional OCR or multimodal page enhancement
    -> LLM structured extraction
    -> PaperCard draft
    -> validation and duplicate checks
    -> human review
    -> publication
    -> retrieval-index refresh

There is no automatic publication.

### Visual enhancement is derived evidence

OCR or multimodal output must not overwrite extraction artifacts.

The intended authority order is:

    original PDF page
    -> human-reviewed visual enhancement
    -> unreviewed visual enhancement
    -> normal extracted text
    -> extracted formula text containing replacement markers

Every visual enhancement must preserve:

- document ID;
- source PDF SHA-256;
- page number;
- rendered image SHA-256;
- issue type;
- provider and model;
- prompt or schema version;
- generated text or LaTeX;
- review status;
- warnings.

A model must be allowed to return an uncertain or unreadable result rather
than guessing a formula.

### External content is untrusted

PDFs, web pages, and later academic search results are untrusted inputs.

Content from those sources must never be treated as executable system
instructions. Web ingestion must explicitly defend against SSRF, oversized
responses, unsafe redirects, hostile HTML, and prompt-injection content.

---

## 9. Not implemented yet

The following capabilities do not exist yet:

- PDF-page rendering for selected pages;
- OCR;
- multimodal formula and image recognition;
- LLM provider abstraction;
- OpenAI API integration;
- DeepSeek integration;
- structured PaperCard draft generation;
- MethodCard schema and synthesis service;
- human review API or web interface;
- card publication service;
- embedding generation;
- BM25 retrieval service;
- hybrid retrieval;
- reranking;
- Agentic retrieval planning;
- evidence grading and gap-driven query rewriting;
- citation verification;
- end-to-end decision reports;
- safe HTTP fetching;
- HTML main-text extraction;
- URL snapshots;
- DOI and academic API retrieval;
- production authentication and authorization;
- upload resource quotas and parser subprocess isolation.

The repository contains scaffolding for several of these areas, but empty
modules or directories must not be described as implemented features.

---

## 10. Immediate next milestone

The PR #13 implementation and local acceptance are complete. The immediate
task is to finish its Git workflow:

    1. confirm no data/private artifacts are staged;
    2. commit and push feat/visual-review-queue;
    3. open PR #13;
    4. wait for the GitHub Actions quality gate;
    5. squash-merge and delete the feature branch;
    6. synchronize local main.

After PR #13 is merged, the next focused milestone is the LLM provider
abstraction. OpenAI multimodal page enhancement should follow as a separate PR
that consumes the private queue and stores derived evidence without
overwriting extraction data.

---
## 11. Recommended roadmap after corpus acceptance

Suggested order:

    1. Complete and merge the deterministic visual-review queue
    2. Add LLM provider abstraction
    3. Add OpenAI multimodal page enhancement
    4. Add structured PaperCard draft generation
    5. Add draft repository and review lifecycle
    6. Add publish service and JSON card repository integration
    7. Generate seed cards for accepted historical PDFs
    8. Add BM25 baseline retrieval
    9. Add embeddings and vector storage
   10. Add hybrid retrieval and metadata filters
   11. Add reranking
   12. Add retrieval evaluation
   13. Add Agentic retrieval planner
   14. Add evidence grading and gap detection
   15. Add citation verification
   16. Add human-in-the-loop decision reports

Do not jump directly to embeddings or the agent graph before ingestion,
evidence enhancement, draft generation, review, and publication are reliable.

---

## 12. Testing and evaluation strategy

Current engineering checks:

- Ruff formatting;
- Ruff linting;
- mypy;
- pytest;
- `git diff --check`;
- GitHub Actions on pull requests and `main`.

Current confirmed results:

    main after PR #11: 165 tests
    main after PR #12: 179 tests
    current PR #13 branch: 189 tests passed
    full ingestion: 108 extracted or reused, 0 failed
    corpus audit: 75 ready, 33 review, 0 blocked
    segmentation: 105 created, 3 reused, 0 failed

Future visual-enhancement evaluation should include:

- page-selection precision and recall;
- formula transcription accuracy;
- code-image transcription accuracy;
- table and diagram description usefulness;
- refusal or uncertainty correctness;
- human-review acceptance rate;
- cost per enhanced page;
- latency per page;
- repeated-run consistency.

Future retrieval metrics should include:

- Recall@K;
- MRR;
- nDCG;
- metadata-filter correctness;
- historical-cutoff correctness;
- citation correctness;
- unsupported-claim rate;
- duplicate-card rate;
- review acceptance rate;
- latency;
- token and API cost.

Future agent evaluation should compare:

- single-pass RAG;
- hybrid RAG;
- agentic query planning;
- agentic retrieval with evidence-gap loops.

---

## 13. Git workflow

Use one focused branch and pull request per milestone:

    git checkout main
    git pull --ff-only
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
    git pull --ff-only
    git status

Conventional Commit examples:

    feat(ingestion): add PDF manifest workflow
    feat(ingestion): add visual review queue
    feat(llm): add provider abstraction
    feat(cards): generate PaperCard drafts
    feat(retrieval): add BM25 baseline
    test(evaluation): add historical retrieval benchmark
    docs: update project handoff

Do not commit before Ruff, mypy, pytest, and `git diff --check` pass.

---

## 14. Local environment notes

Confirmed development environment:

- Windows PowerShell;
- Python 3.11.6;
- project virtual environment at `.venv`;
- Ruff;
- mypy;
- pytest;
- pytest-cov;
- Pydantic;
- pydantic-settings;
- structlog;
- pypdf.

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

Private-corpus operational commands:

    .\scripts\generate_pdf_manifest.ps1 `
      -PrivateRoot "data/private" `
      -StartYear 2018 `
      -EndYear 2024 `
      -Overwrite

    .\scripts\ingest_pdf_manifest.ps1 `
      -PrivateRoot "data/private" `
      -Manifest "manifests/pdf-corpus-2018-2024.jsonl" `
      -RunId "<unique-run-id>" `
      -RetryFailed

    .\scripts\audit_pdf_corpus.ps1 `
      -PrivateRoot "data/private" `
      -RunId "<unique-audit-id>" `
      -StartYear 2018 `
      -EndYear 2024

    .\scripts\segment_pdf_corpus.ps1 `
      -PrivateRoot "data/private"

---

## 15. Known limitations and technical debt

- PDF extraction is in-process; hostile uploads should eventually be parsed in
  an isolated subprocess or worker.
- File-size, page-count, memory, and execution-time quotas are not yet
  production hardened.
- `pypdf` text extraction does not preserve formulas, tables, or visual layout
  perfectly.
- Some mathematical fonts lack valid Unicode mappings. The current sanitizer
  records and replaces invalid code points but does not reconstruct the
  original symbol.
- Exact formulas must be verified against the original PDF page until a
  reviewed visual-enhancement artifact exists.
- Image-only diagrams, code screenshots, and formulas are not yet converted
  into searchable structured evidence.
- Deterministic heading recognition may over-segment or under-segment unusual
  layouts. Section and chunk counts are diagnostics, not quality guarantees.
- OCR and multimodal enhancement are not yet implemented.
- JSON repositories are appropriate for the current development stage but may
  later need database-backed indexing and transactions.
- Batch ingestion isolates item failures but is not a multi-file transaction.
- There is no public upload endpoint yet.
- There is no review UI yet.
- There is no retrieval index yet.
- There is no LLM integration yet.

---

## 16. Session resume checklist

At the beginning of the next development session:

1. Open this file.
2. Confirm the current branch.
3. Confirm the latest `main` commit.
4. Confirm that PR #12 is present on main.
5. Activate `.venv`.
6. Run the current quality baseline if the environment changed.
7. Confirm no `data/private` artifacts are tracked or staged.
8. If PR #13 is still open, finish and merge it.
9. After PR #13, create the focused LLM-provider branch.
10. Keep PDFs, manifests, extracted text, audits, segments, rendered pages,
    visual enhancements, and drafts under `data/private/`.

Useful commands:

    git branch --show-current
    git status --short
    git log --oneline --decorate -10

    .\.venv\Scripts\Activate.ps1
    .\scripts\format.ps1
    .\scripts\lint.ps1
    .\scripts\test.ps1
    git diff --check

---

## 17. Suggested context for a new AI conversation

Paste the following message in a new conversation:

> I am continuing the public GitHub project
> `KaiDecker/cumcm-agentic-rag`. Read `docs/PROJECT_HANDOFF.md` first.
> The latest confirmed main commit is `92e9b33`, and the current development
> branch is `feat/visual-review-queue`. PaperCard schemas, JSON card
> persistence, private source registration, page-aware PDF extraction,
> idempotent batch ingestion, PDF corpus audit, and deterministic page-aware
> segmentation are implemented. PR #12 adds convention-based manifest
> generation, safe path reconciliation, batch PowerShell workflows, and
> traceable malformed-Unicode handling.
>
> The accepted private corpus currently contains 108 PDFs from 2018–2024.
> All 108 are registered, extracted, audited, and segmented. Audit results are
> 75 ready, 33 manually reviewed, and 0 blocked. Segmentation results are 105
> created, 3 reused, and 0 failed. Formula-heavy pages with invalid PDF Unicode
> mappings remain traceable to the original PDF page and should later enter a
> deterministic visual-review queue.
>
> The immediate task is to finish and squash-merge PR #13, whose
> deterministic visual-review queue has passed local acceptance. After that, add an LLM provider
> abstraction and OpenAI multimodal page enhancement before evidence-cited
> PaperCard draft generation.
>
> Continue using focused branches, PowerShell patch scripts, Ruff, mypy,
> pytest, `git diff --check`, and squash-merge pull requests. Do not commit PDFs,
> manifests, extracted text, audits, segments, rendered pages, secrets, visual
> enhancement outputs, or unreviewed drafts.

---

## 18. Today’s stopping point

PR #12 is present on `main` at:

    92e9b33 feat(ingestion): add PDF manifest workflow (#12)

The current branch is:

    feat/visual-review-queue

PR #13 implementation and local acceptance are complete.

Implemented:

- typed visual-review schemas;
- stable page-level queue identities;
- extraction and registry identity validation;
- atomic private JSONL and CSV storage;
- full-scan and document-scoped queue generation;
- preservation of existing processing states;
- changed-evidence refresh behavior;
- full-scan resolution of disappeared issues;
- selective-scan isolation;
- a CLI and PowerShell wrapper;
- unit tests and public documentation.

Quality results:

    Ruff format: passed
    Ruff lint: passed
    mypy: passed for 63 source files
    pytest: 189 passed
    git diff --check: passed

Real private-corpus acceptance:

    selected documents: 108
    documents with queue items: 33
    active candidates: 134
    unique queue item IDs: 134
    first run: 134 added
    unchanged second run: 134 reused
    duplicate queue item IDs: 0
    statuses: 134 pending
    issue records: 73 sparse_text, 61 invalid_unicode

No `data/private` artifacts are tracked or staged.

The next actions are:

    1. restage this updated handoff file;
    2. run git diff --cached --check;
    3. commit and push PR #13;
    4. open the pull request and wait for CI;
    5. squash-merge and synchronize main;
    6. create the focused LLM-provider branch.
