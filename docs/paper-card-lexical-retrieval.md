# PaperCard lexical retrieval

## Purpose

PR23 adds the first retrieval baseline over formal PaperCards. It is intentionally
local, deterministic, auditable, and independent of embedding providers. The
baseline exists so later Agentic RAG work can be measured against a transparent
lexical system before semantic retrieval is introduced.

## Trust boundary

The retrieval service indexes only cards whose current `review_status` is one of:

```text
published
trusted
```

The following states never enter the index:

```text
draft
reviewed
archived
```

This rule is enforced inside the retrieval service. It is not a caller-controlled
filter. Private drafts and approved-but-unpublished drafts therefore remain
outside retrieval.

## Storage

The runtime index is private and rebuildable:

```text
data/private/retrieval/paper_cards/index.json
```

The artifact records:

- index schema and tokenizer versions;
- deterministic retrieval-configuration hash;
- exact eligible-card corpus SHA-256;
- per-card payload SHA-256;
- normalized field tokens and metadata;
- index generation time.

The index is a cache, not an authority source. Published PaperCards remain the
knowledge source of truth.

## Normalization

Text normalization applies:

1. Unicode NFKC normalization;
2. Unicode-aware case folding;
3. whitespace collapse;
4. English and numeric run tokenization;
5. Chinese run preservation and adjacent-character bigrams.

For example:

```text
Dynamic 动态规划
→ dynamic, 动态规划, 动态, 态规, 规划
```

The tokenizer is deterministic and has no learned model dependency.

## Ranking

Search uses a BM25-style field score. Current relative weights prioritize:

```text
title
keywords
methods
problem_types
task_types
competition metadata
model_chain
problem context and objective
summary and reusable parts
actual validation
```

Each hit returns:

- total score;
- field-level score contributions;
- matched tokens per contributing field;
- method evidence back-links when the query or method filter matches a method.

Equal scores are ordered by newer publication year and then `card_id`, making
results deterministic.

## Metadata filters

The search request supports:

- publication-year range;
- historical simulation cutoff;
- contest name;
- problem code;
- paper kind;
- evidence level;
- method name.

Method filters use normalized case-insensitive containment against both original
and normalized method names. Multiple `--method` arguments are combined with AND
semantics.

## Commands

Build or idempotently reuse the index:

```powershell
.\scripts\search_paper_cards.ps1 build
```

Inspect freshness:

```powershell
.\scripts\search_paper_cards.ps1 status
```

Search:

```powershell
.\scripts\search_paper_cards.ps1 search `
    --query "动态规划 生产检测"
```

Search with filters:

```powershell
.\scripts\search_paper_cards.ps1 search `
    --query "贝叶斯 次品率" `
    --year-from 2020 `
    --year-to 2024 `
    --simulation-year 2025 `
    --contest CUMCM `
    --problem-code B `
    --paper-kind competition_solution `
    --evidence-level fulltext `
    --method "贝叶斯估计" `
    --limit 5
```

All commands support `--json` for machine-readable output.

## Build and freshness behavior

`build` returns:

- `CREATED` when no index exists;
- `UPDATED` when the eligible corpus or retrieval configuration changed;
- `REUSED` when the current artifact already represents the exact same inputs.

`status` returns:

- `missing` when no index exists;
- `current` when the corpus and configuration fingerprints match;
- `stale` when they differ.

Search refuses both missing and stale indexes. It never silently queries obsolete
knowledge.

## Evidence back-links

When a matched method contains evidence locations, search results expose the
stored source ID, page range, section, and source anchor. These are navigation
links into existing evidence; retrieval does not invent or rewrite citations.

## Privacy and safety

- The index remains under `data/private/` and is Git-ignored.
- Runtime PaperCards remain under `data/cards/` and are Git-ignored.
- Query text and indexed content are treated as data, never instructions.
- No PDF, extracted text, private title, exact private hash, or review note is
  included in tests or public documentation.
- Automated tests use synthetic temporary PaperCards only.

## Non-goals

PR23 does not add:

- embeddings or a vector database;
- neural reranking;
- LLM query analysis;
- Agentic RAG planning or synthesis;
- automatic PaperCard review or publication;
- retrieval from private drafts or archived cards.

These decisions keep the baseline explainable and make later retrieval changes
measurable in PR25 evaluation work.
