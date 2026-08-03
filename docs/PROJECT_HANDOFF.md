# CUMCM Agentic RAG Project Handoff

**Last updated:** 2026-08-03
**Repository:** `KaiDecker/cumcm-agentic-rag`
**Default branch:** `main`
**Latest confirmed main commit:** `39c6974 feat(llm): add provider abstraction (#14)`
**Confirmed main quality baseline:** Ruff, mypy, and **212 pytest tests** passing
**Current development branch:** `feat/openai-multimodal-page-enhancement`
**Current branch quality baseline:** Ruff and mypy passing, **245 pytest tests** passing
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

PR #14 was squash-merged into `main` at:

    39c6974 feat(llm): add provider abstraction (#14)

Confirmed recent main history:

    39c6974 feat(llm): add provider abstraction (#14)
    8ada89f feat(ingestion): add visual review queue (#13)
    92e9b33 feat(ingestion): add PDF manifest workflow (#12)
    65a8b6d feat(ingestion): add paper structure segmentation (#11)
    226e209 feat(ingestion): add PDF corpus audit workflow (#10)

The current branch is:

    feat/openai-multimodal-page-enhancement

PR #15 adds official OpenAI Responses image input, strict JSON Schema output,
selected-page PDF rendering, deterministic queue selection, private derived
evidence storage, and queue status transitions. It remains dry-run-only by
default. Unit tests use fake transports and providers, and no real API request
is part of the quality gate.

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
| Visual review queue | Complete | PR #13 |
| LLM provider abstraction and DeepSeek text adapter | Complete | PR #14 |
| OpenAI and Qwen multimodal page enhancement | In progress | PR #15 |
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
blank. The deterministic visual-review queue currently identifies 134 candidate
pages across 33 documents and retains their original PDF page numbers. A future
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

    main after PR #12: 179 passed
    main after PR #13: 189 passed
    main after PR #14: 212 passed
    current PR #15 branch: 237 tests expected before local validation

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
### 4.13 LLM provider abstraction and DeepSeek text adapter

PR #14 introduces a provider-neutral synchronous text-generation boundary.
The implemented public surface includes:

- typed messages, requests, responses, usage, response formats, and explicit
  model capabilities;
- an `LlmProvider` protocol for later card-generation and agent services;
- a deterministic `FakeProvider` for unit tests and offline workflows;
- client-side Pydantic validation above provider JSON-object mode;
- a DeepSeek OpenAI-compatible Chat Completions adapter;
- typed configuration, capability, authentication, balance, invalid-request,
  rate-limit, server, transport, response, and structured-output failures;
- bounded retry for transport failures, HTTP 429, and HTTP 5xx responses;
- normalized request IDs, provider request IDs, model IDs, finish reasons,
  attempt counts, latency, and token usage;
- an explicit dry-run-first PowerShell smoke-test wrapper.

Safe defaults are intentional:

    CUMCM_LLM_PROVIDER=disabled
    CUMCM_LLM_API_KEY_ENV=DEEPSEEK_API_KEY

The API secret is resolved from the named environment variable only when a
provider is constructed. It is not stored in the settings model, printed by the
smoke-test command, or committed to Git.

The DeepSeek adapter declares text input and JSON-object output. It explicitly
declares no image input, strict server-side JSON Schema, tool calling, or
exposed reasoning support. Provider reasoning fields are not retained in the
normalized response.

PR #14 does not call OpenAI, send images, render PDF pages, consume the private
visual-review queue, or create PaperCard drafts.

---

### 4.14 OpenAI selected-page visual enhancement

PR #15 adds a dry-run-first workflow above the deterministic visual-review
queue. It introduces:

- portable inline image inputs and strict JSON Schema request metadata;
- an official OpenAI Responses adapter with typed retries and errors;
- explicit DeepSeek rejection of image and strict-schema requests;
- selected-page PNG rendering with PyMuPDF and source-hash verification;
- a deterministic default limit of five pages and a hard limit of 25;
- private rendered-page and derived-evidence stores;
- source, extraction, render, provider, model, prompt, request, latency, and
  token provenance;
- `completed`, `needs_review`, and per-page `failed` queue transitions;
- idempotent reuse when all relevant evidence and request identities match;
- a PowerShell wrapper that does not render, read a key, or call an API unless
  `-Execute` is supplied explicitly.

Private outputs are stored under:

    data/private/rendered_pages/pdf/
    data/private/visual_enhancements/pdf/

The original PDF page remains authoritative. Derived output with low confidence
or warnings must be reviewed and never overwrites extraction or segmentation
artifacts.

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
    ├── rendered_pages/
    ├── visual_enhancements/
    └── drafts/

The `visual_review/` directory contains the deterministic PR #13 queue. PR #15
uses `rendered_pages/` for selected private PNGs and `visual_enhancements/` for
separate multimodal-derived evidence. None of these private artifacts are
committed.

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
- OpenAI API integration;
- real visual-review queue consumption;
- persistent LLM invocation artifacts and cost accounting;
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

PR #15 is the current focused milestone:

    feat(ingestion): add OpenAI visual page enhancement

Its acceptance sequence is:

    1. apply the PR #15 patch on feat/openai-multimodal-page-enhancement;
    2. run Ruff format and lint;
    3. run mypy and all pytest tests;
    4. run git diff --check;
    5. run the OpenAI visual command without -Execute;
    6. confirm no secret or data/private artifact is staged;
    7. commit, push, open PR #15, and wait for CI;
    8. squash-merge and synchronize main.

No real OpenAI request is required for PR #15 acceptance. The selected-page
wrapper is a dry run unless `-Execute` is supplied explicitly. After a local API
key and prepaid balance are available, the first paid acceptance run must select
one explicit queue item and compare its derived JSON with the original PDF page
before increasing the batch.

---

## 11. Recommended roadmap after corpus acceptance

Suggested order:

    1. Complete and merge OpenAI selected-page visual enhancement
    2. Run one-page paid visual acceptance after a local key is available
    3. Add structured PaperCard draft generation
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
    main after PR #13: 189 tests passed
    main after PR #14: 212 tests passed
    current PR #15 branch: 237 tests expected before local validation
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
- pypdf;
- PyMuPDF for explicitly selected page rendering.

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

DeepSeek smoke-test planning command; this does not send a request:

    .\scripts\smoke_test_deepseek.ps1

A real DeepSeek request requires local environment configuration and an explicit
`-Execute` switch. Real keys belong only in the process environment or the
untracked `.env` file.

OpenAI selected-page planning command; this does not render or send a request:

    .\scripts\enhance_visual_review_pages.ps1 `
      -PrivateRoot "data/private" `
      -MaxPages 5

A paid request additionally requires `OPENAI_API_KEY`, an explicit queue item,
and the `-Execute` switch.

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
- Visual enhancement is limited to explicitly selected pages and still requires
  human verification before derived content becomes trusted evidence.
- Deterministic heading recognition may over-segment or under-segment unusual
  layouts. Section and chunk counts are diagnostics, not quality guarantees.
- PR #15 uses multimodal enhancement rather than a deterministic OCR engine; a
  dedicated OCR comparison remains future work.
- JSON repositories are appropriate for the current development stage but may
  later need database-backed indexing and transactions.
- Batch ingestion isolates item failures but is not a multi-file transaction.
- There is no public upload endpoint yet.
- There is no review UI yet.
- There is no retrieval index yet.
- OpenAI image input is synchronous, cost-bounded, and local-command driven;
  there is no production queue worker, budget service, or review UI yet.

---

## 16. Session resume checklist

At the beginning of the next development session:

1. Open this file.
2. Confirm `39c6974` or a later PR #15 merge is present on `main`.
3. Confirm the current feature branch before applying changes.
4. Activate `.venv` and run the current quality baseline if needed.
5. Confirm no `data/private` artifacts, `.env`, or API keys are tracked.
6. Keep `CUMCM_LLM_PROVIDER=disabled` unless a deliberate local request is
   being tested.
7. Never commit `OPENAI_API_KEY` or `DEEPSEEK_API_KEY`.
8. Run the visual command without `-Execute` for ordinary development checks.
9. For the first paid test, select one explicit queue item and inspect the
   original page, derived JSON, warnings, token usage, and queue transition.
10. Keep rendered pages, visual enhancements, and invocation evidence private.

Useful commands:

    git branch --show-current
    git status --short
    git log --oneline --decorate -10

    .\.venv\Scripts\Activate.ps1
    .\scripts\format.ps1
    .\scripts\lint.ps1
    .\scripts\test.ps1
    git diff --check

    .\scripts\smoke_test_deepseek.ps1

---

## 17. Suggested context for a new AI conversation

Paste the following message in a new conversation:

> I am continuing the public GitHub project
> `KaiDecker/cumcm-agentic-rag`. Read `docs/PROJECT_HANDOFF.md` first.
> The latest confirmed main commit is `8ada89f`, and the current development
> branch is `feat/llm-provider-abstraction`. The ingestion stack, accepted
> 2018–2024 private corpus, deterministic segmentation, and visual-review queue
> are implemented. The accepted corpus contains 108 PDFs; the visual-review
> queue currently contains 134 unique candidates across 33 documents.
>
> PR #14 establishes a provider-neutral synchronous text-generation boundary,
> deterministic FakeProvider, typed errors and retries, client-side Pydantic
> structured-output validation, and a DeepSeek OpenAI-compatible text adapter.
> LLM use is disabled by default. Tests inject fake HTTP transport and must not
> make real API calls. API keys remain local and must never be committed.
>
> OpenAI, image input, PDF-page rendering, paid visual processing, queue status
> transitions, and PaperCard draft generation remain outside PR #14. After PR
> #14 is merged, add OpenAI multimodal page enhancement as a separate focused
> change with cost limits and private derived-evidence storage.
>
> Continue using focused branches, PowerShell patch scripts, Ruff, mypy,
> pytest, `git diff --check`, and squash-merge pull requests. Do not commit PDFs,
> manifests, extracted text, audits, segments, rendered pages, secrets, visual
> enhancement outputs, invocation records, or unreviewed drafts.

---

## 18. Today’s stopping point

PR #14 is present on `main` at:

    39c6974 feat(llm): add provider abstraction (#14)

The current branch is:

    feat/openai-multimodal-page-enhancement

PR #15 is in progress. Its scope is official OpenAI Responses image input,
strict JSON Schema, selected-page rendering, deterministic queue consumption,
private derived-evidence storage, queue transitions, dry-run and page-count cost
controls, tests, and documentation. No real OpenAI request is required for code
acceptance, and no private artifact or secret may be committed.

Confirmed local branch baseline:

    mypy: 81 source files
    pytest: 237 passed
    real API requests during validation: 0

After the code PR is merged and a local OpenAI key is available, run a separate
one-page paid acceptance check with an explicit queue item. Do not process the
full 134-page queue before reviewing quality and token usage.
### PR #15 Qwen vision extension

PR #15 retains the official OpenAI Responses adapter and adds the official
Alibaba Cloud Model Studio Qwen vision path. The initial online acceptance
profile is `qwen3.7-flash` over the OpenAI-compatible Chat Completions API,
with `DASHSCOPE_API_KEY` resolved only at provider construction time. Qwen
uses JSON-object mode plus local Pydantic validation; strict server-side JSON
Schema remains specific to the OpenAI adapter. A generated public image probe and one real private `invalid_unicode` page have
passed; the private page was persisted as a valid `needs_review` artifact with
no processing failure. Qwen-OCR remains a planned
separate transcription stage rather than being silently treated as a strict
structured-output provider.

### PR #16 capability-based provider routing

PR #16 is the next focused milestone after merged PR #15. It separates provider
selection by capability and introduces these named profiles:

- `openai`: official OpenAI for text and vision;
- `deepseek_qwen`: official DeepSeek for text and official Qwen for vision;
- `qwen`: official Qwen for text and vision;
- `disabled`: backward-compatible fallback to `CUMCM_LLM_PROVIDER`.

The routing layer does not resolve API keys. Text and vision model, base URL,
key-variable name, and output-token limits can be overridden independently.
The visual-enhancement command uses the resolved vision route, retains an
explicit one-run provider override, and remains dry-run-first.

PR #16 deliberately excludes automatic provider fallback and the experimental
Codex/SharedChat bridge. The latter remains a separate PR #17 candidate after
capability routing is stable.

Expected PR #16 local quality baseline:

    mypy: 85 source files
    pytest: 254 passed
    real API requests during validation: 0

## PR #17 scope: generic third-party Codex CLI bridge

PR #17 adds an opt-in `third_party_codex` profile for both text and vision. The
project invokes the locally installed `codex exec` command and deliberately
leaves gateway URL, provider ID, Responses transport details, authentication
variable, and static headers in the user's `~/.codex/config.toml`. No specific
third-party service or domain is hard-coded.

Bridge runs use a temporary isolated workspace, `--ephemeral`, a read-only
sandbox, approval policy `never`, and disabled shell/unified-exec/multi-agent
features. The final response is captured with `--output-last-message`; strict
structured requests also use `--output-schema`. Token usage may be unavailable
through this transport and is recorded as zero rather than guessed. Real private
page execution remains opt-in and must follow a public synthetic-image probe.
