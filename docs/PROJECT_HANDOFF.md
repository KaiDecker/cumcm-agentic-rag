# CUMCM Agentic RAG — Project Handoff

> Last updated: 2026-07-30  
> Repository: `https://github.com/KaiDecker/cumcm-agentic-rag`  
> Default branch: `main`

## 1. Project goal

Build an auditable Agentic RAG system for mathematical modeling competitions.

The system should accept a new modeling problem and attachments, retrieve structurally similar historical solutions and academic evidence, compare candidate modeling routes, and generate a decision report plus a coding handoff package.

The project is not intended to be a formula-perfect paper archive. Its primary purpose is method selection, evidence-supported route comparison, implementation planning, and traceable decision making.

Core product flow:

```text
Problem statement and attachments
→ problem decomposition
→ retrieval planning
→ local paper-card retrieval
→ academic and web research
→ evidence grading
→ gap detection and query rewriting
→ candidate method synthesis
→ citation verification
→ human approval
→ decision report
→ coding handoff bundle
```

## 2. Current repository status

Current `main` history:

```text
6570e14 feat(cards): add paper card domain models (#3)
3d341cd ci: add Python quality gate workflow (#2)
3334f23 feat(core): add typed configuration and structured logging (#1)
8e3da8a chore: initialize agentic rag project structure
```

Current quality status:

```text
Ruff format: passed
Ruff lint: passed
mypy: passed
pytest: 26 passed
GitHub Actions: passed on pull requests and pushes to main
```

The working tree should be clean before starting the next feature:

```powershell
git checkout main
git pull
git status
```

Expected output:

```text
On branch main
Your branch is up to date with 'origin/main'.
nothing to commit, working tree clean
```

## 3. Implemented features

### 3.1 Core configuration

Implemented with `pydantic-settings`:

- typed settings;
- `.env` loading;
- environment prefix `CUMCM_`;
- development, test, and production modes;
- host, port, log level, and log format validation;
- cached settings access.

Relevant files:

```text
src/cumcm_agent/core/config.py
src/cumcm_agent/core/exceptions.py
```

### 3.2 Structured logging

Implemented with `structlog` and Python standard logging:

- console and JSON output;
- compatibility with future Uvicorn and FastAPI logs;
- context binding;
- credential-field redaction;
- nested secret redaction;
- type-checked processor chains.

Relevant file:

```text
src/cumcm_agent/core/logging.py
```

### 3.3 Engineering quality gate

Implemented in:

```text
.github/workflows/ci.yml
```

The workflow runs on:

- pull requests targeting `main`;
- pushes to `main`;
- manual dispatch after the workflow exists on the default branch.

Checks:

```text
ruff format --check
ruff check
mypy src
pytest
```

Repository line endings are standardized with `.gitattributes`:

- Python, YAML, TOML, Markdown, JSON, HTML, CSS, and JavaScript use LF;
- PowerShell, BAT, and CMD use CRLF.

Historical red GitHub Actions entries came from the initially empty workflow files. They are harmless and should not be treated as current failures.

### 3.4 Paper-card domain model

The repository now has a unified `PaperCard` schema for both competition papers and academic papers.

Implemented objects:

```text
PaperCard
PaperSource
EvidenceLocation
CompetitionMetadata
AcademicMetadata
MethodMention
PaperMethodLink
```

Relevant files:

```text
src/cumcm_agent/cards/enums.py
src/cumcm_agent/cards/schemas.py
src/cumcm_agent/cards/relations.py
src/cumcm_agent/cards/__init__.py
docs/card-schema.md
```

## 4. Card design decisions

### 4.1 Paper cards and method cards are separate knowledge objects

The project deliberately does not use one giant universal card.

```text
PaperCard = source-centered record
MethodCard = decision-centered reusable knowledge
```

A paper card answers:

- What did this paper actually do?
- What problem did it solve?
- Which methods were used and for what purpose?
- What data, assumptions, validation, and limitations were reported?
- Which parts can or cannot be transferred to a new competition problem?
- Where is the source evidence?

A future method card will answer:

- When should this method be considered?
- What inputs and assumptions does it require?
- When should it be avoided?
- What implementation and validation checklist should be used?
- Which papers support the guidance?

A paper may use many methods, and one method may appear in many papers. The relation is represented through `MethodMention` and `PaperMethodLink`.

### 4.2 Competition and academic papers share `PaperCard`

Both are papers, so they use the same top-level schema.

They are distinguished by:

```text
paper_kind = competition_solution
paper_kind = academic_research
```

Competition papers emphasize:

- full problem decomposition;
- subquestion dependencies;
- model chains;
- implementation under competition time constraints;
- validation and paper narrative.

Academic papers emphasize:

- research contribution;
- baselines;
- assumptions;
- theoretical support;
- reproducibility;
- method evidence.

### 4.3 Evidence level must reflect what was actually read

Supported levels:

```text
metadata_only
abstract_only
partial_text
image_only
fulltext
```

A URL does not automatically imply full text.

A card generated from an academic API abstract must be marked `abstract_only`. A page that mainly contains images must be marked `image_only` or `partial_text`. The system must never claim to have read inaccessible full text.

### 4.4 Human review is mandatory

AI-generated cards enter a draft state.

Planned lifecycle:

```text
generated
→ draft
→ reviewed
→ published
→ trusted
         ↘ archived
```

Automatic ingestion must not directly publish into the production retrieval index.

### 4.5 Historical simulation cutoff is enforced before ranking

Default rule:

```text
publication year Y
→ available_for_simulation_from = Y + 1
```

Example:

```text
publication_year = 2018
available_for_simulation_from = 2019
```

When simulating a 2021 competition, only papers available by the configured historical cutoff may enter retrieval. This filter must run at the repository/database query layer, before BM25 or vector ranking.

## 5. Source data situation

Available competition-paper sources:

```text
2016–2024: PDF files available
2025: no local PDFs; official URLs available
```

Recommended source handling:

### 2016–2024

Use uploaded PDFs as the primary content source. Store PDF hashes and internal document identifiers. An official URL may also be stored for provenance.

### 2025

Use URL ingestion. Detect whether the page contains full text, partial text, images, an abstract, or metadata only. If the official page is image-based, create a low-evidence draft and request manual verification rather than fabricating full-text analysis.

Private documents must remain under:

```text
data/private/
```

They must not be committed to GitHub.

Reviewed, original summary cards may be committed under:

```text
data/cards/
```

## 6. Planned ingestion model

The long-term ingestion path must run inside the project through APIs and the local web interface.

Supported inputs should eventually include:

```text
PDF
URL
DOI
academic-search result
title and abstract
TXT or Markdown
```

Paper ingestion flow:

```text
input validation
→ safe source fetch
→ text and metadata extraction
→ evidence-level detection
→ LLM structured extraction
→ Pydantic validation
→ deduplication
→ draft storage
→ human review
→ publication
→ index refresh
```

Method-card generation will be an aggregation workflow:

```text
multiple reviewed PaperCards
+ reliable academic evidence
+ human confirmation
→ MethodCard draft
→ review
→ publication
```

Method cards should not initially be bulk-generated from model memory alone.

## 7. Planned Agentic RAG architecture

Recommended architecture:

```text
workflow skeleton + agent decisions at selected nodes
```

Avoid starting with many role-playing agents. Use one typed orchestration graph with deterministic tools and limited loops.

Planned nodes:

```text
analyze_problem
plan_retrieval
retrieve_local
research_external
grade_evidence
detect_gaps
rewrite_queries
synthesize_methods
verify_citations
generate_report
human_approval
```

Agent responsibilities:

- decide which retrieval sources are needed;
- generate Chinese and English search queries;
- judge evidence relevance and authority;
- identify evidence gaps;
- rewrite queries and retry within a fixed budget;
- compare conservative, balanced, and ambitious modeling routes;
- verify that critical claims have supporting evidence IDs.

## 8. Planned RAG architecture

The current final product concept is a hybrid, card-level RAG.

Local retrieval roadmap:

```text
metadata filtering
→ BM25 lexical recall
+ embedding semantic recall
→ reciprocal-rank fusion
→ reranking
→ top evidence for generation
```

Important filters:

```text
historical cutoff
paper type
problem type
method tags
evidence level
review status
```

Do not begin with GraphRAG or a large knowledge graph. First prove hybrid retrieval quality with a benchmark.

## 9. Evaluation requirements

This project is also intended as an AI/RAG/Agent internship portfolio project. Evaluation is therefore a first-class feature rather than optional polish.

Planned retrieval metrics:

```text
Recall@5
Recall@10
MRR
nDCG@10
```

Planned report and agent metrics:

```text
citation correctness
evidence-free claim rate
route coverage
human acceptance rate
average latency
P95 latency
token cost
search-call count
failure recovery rate
```

The benchmark should compare:

```text
single LLM
lexical RAG
hybrid RAG
Agentic RAG
```

Never place invented metric values in the README or résumé. Only publish measured results.

## 10. Security requirements

The project will fetch PDFs and webpages and therefore must treat all retrieved content as untrusted data.

Required protections:

```text
SSRF protection
private-network URL blocking
redirect revalidation
file-size limits
content-type validation
PDF safety limits
HTML sanitization
prompt-injection isolation
secret redaction
API-key isolation
timeouts and retries
```

External text must never be interpreted as system instructions.

Do not commit:

```text
.env
API keys
PDF files
web snapshots
data/private/
runs/
local databases
user uploads
```

## 11. Git and pull-request workflow

Never develop directly on `main`.

Standard flow:

```powershell
git checkout main
git pull
git checkout -b feat/example-feature
```

After modification:

```powershell
.\scripts\format.ps1
.\scripts\lint.ps1
.\scripts\test.ps1

git status
git diff --check
git diff
```

Commit only after all checks pass:

```powershell
git add -A
git diff --cached --stat
git diff --cached --check
git commit -m "feat(scope): describe change"
git push -u origin feat/example-feature
```

Create and verify a PR:

```powershell
gh pr create --base main --head feat/example-feature
gh pr checks --watch
gh pr view --web
```

Merge:

```powershell
gh pr merge --squash --delete-branch
```

Then synchronize:

```powershell
git checkout main
git pull
git status
```

Conventional Commit prefixes:

```text
feat
fix
refactor
test
docs
perf
chore
ci
security
```

## 12. Completed pull requests

### PR #1

```text
feat(core): add typed configuration and structured logging
```

Main commit:

```text
3334f23
```

### PR #2

```text
ci: add Python quality gate workflow
```

Main commit:

```text
3d341cd
```

### PR #3

```text
feat(cards): add paper card domain models
```

Main commit:

```text
6570e14
```

## 13. Recommended next development sequence

The immediate next feature should be local persistence for cards.

Suggested branch:

```text
feat/card-json-repository
```

Suggested commit:

```text
feat(cards): add JSON paper card repository
```

Scope:

- define a `PaperCardRepository` protocol;
- implement JSON-file persistence for local development;
- use atomic writes;
- load and validate cards through `PaperCard`;
- list cards;
- fetch by ID;
- create and update cards;
- prevent accidental overwrite;
- filter by historical year, paper kind, review status, and evidence level;
- detect duplicate card IDs, DOI values, file hashes, and normalized titles;
- add repository unit tests;
- add fixture cards.

Recommended following branches:

```text
feat/card-json-repository
feat/pdf-document-ingestion
feat/url-document-ingestion
feat/paper-card-generation
feat/batch-paper-import
feat/bm25-retrieval
feat/embedding-retrieval
feat/hybrid-reranking
feat/agent-problem-analysis
feat/agent-retrieval-loop
feat/report-citation-audit
feat/evaluation-benchmark
feat/observability
```

## 14. Important non-goals for the early versions

Do not prioritize these yet:

```text
perfect formula OCR
complete table restoration
GraphRAG
many conversational agents
automatic full-paper writing
model fine-tuning
browser automation
large knowledge graphs
```

The highest-value sequence is:

```text
reliable ingestion
→ validated cards
→ hybrid retrieval
→ evaluation
→ agentic evidence loop
→ observability
→ deployment
```

## 15. How to resume in a new AI conversation

Upload this file together with either the repository ZIP or a link to the public repository.

Use a prompt similar to:

```text
This is the handoff document for my CUMCM Agentic RAG project.
Read it first, then inspect the current repository state.
Do not assume unfinished features exist.
Continue from the recommended next branch and preserve the existing Git/PR workflow.
Before proposing a commit, include code changes, tests, validation commands,
branch name, commit message, PR title, and PR description.
```

Before applying any new patch, confirm:

```powershell
git branch --show-current
git status --short
git log --oneline --decorate -5
```

## 16. Current next action

At the time of this handoff, `main` is clean and PR #3 has been merged.

The next action is:

```powershell
git checkout main
git pull
git checkout -b feat/card-json-repository
```

Then implement and test the JSON repository before starting PDF or URL ingestion.
