# Roadmap

This file records the real implementation sequence. Old plans remain visible as
superseded history instead of silently reusing their PR numbers.

## Completed

- PR1–PR5: project foundation and PaperCard domain/repository.
- PR6–PR13: source registry, PDF ingestion, audit, segmentation, manifests, and
  visual-review queue.
- PR14–PR17: provider abstraction, visual providers, capability routing, and
  third-party Codex CLI bridge.
- PR18: visual human adjudication.
- PR19: approved visual-page promotion.
- PR20: promotion-aware re-segmentation.
- PR21: private segmentation-aware PaperCard drafts.

See `project-history.md` for individual commits and documentation links.

## Current

### PR22 — PaperCard review and publication

- deterministic current-source and method-evidence checks;
- append-only review ledger;
- `human`, `automated_verifier`, and `human_override` decision attribution;
- explicit warning acknowledgement;
- fingerprint-bound human approval;
- atomic formal publication and private publication provenance;
- historical documentation repair from PR1 onward;
- durable agent collaboration rules and context-export support.

Automated verifier events do not authorize publication in PR22.

## Planned

### PR23 — lexical retrieval and metadata filters

- read only `published` or `trusted` PaperCards;
- metadata filters for year, contest, problem, paper kind, method, and evidence;
- deterministic BM25-style lexical ranking;
- Chinese/English query normalization;
- field contribution and citation back-links;
- no embedding-provider dependency in the baseline.

### PR24 — Agentic RAG query flow

```text
query analysis
→ retrieval plan
→ evidence retrieval and selection
→ answer synthesis
→ citation verification
→ final answer or evidence-insufficient refusal
```

### PR25 — evaluation and regression

- Recall@K and MRR;
- citation correctness and answer faithfulness;
- unsupported-claim rate;
- formula/table recovery checks;
- provider reliability, latency, and cost.

### PR26 — API, UI, packaging, and release

- FastAPI/CLI query surface;
- local review and document UI;
- citation-to-PDF navigation;
- provider status and run reports;
- Docker/install documentation;
- public demo without private corpus data.

## Deferred backlog

- resumable, rate-limited, budget-bounded batch visual enhancement;
- optional vector embeddings after lexical evaluation exists;
- risk-based automatic approval after sufficient labeled review history;
- random sampling of automatically approved results;
- experimental Codex SDK transport after parity with verified `codex exec`.

## Superseded numbering

The early conversation plan assigned PR19 to batch visual enhancement, PR20 to a
canonical evidence layer, and PR22 to retrieval. Actual merged PR19–PR21 instead
implemented approved-page promotion, promotion-aware segmentation, and private
PaperCard drafts. Those merged commits are authoritative. Unimplemented ideas
were moved to the backlog or renumbered; old numbers must not be reused.
