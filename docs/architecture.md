# Architecture

## Product goal

CUMCM Agentic RAG is an auditable research and decision-support system for
mathematical modeling. It is not an automatic competition-answer generator.
Provenance, historical availability, uncertainty, and review are first-class
constraints.

## Current evidence pipeline

```text
private PDF
→ document registry and manifest
→ page-aware extraction
→ corpus audit and deterministic segmentation
→ visual-review queue for suspicious pages
→ capability-routed visual enhancement
→ fingerprint-bound human visual adjudication
→ promotion of approved visual page text
→ promotion-aware re-segmentation
→ private PaperCard draft generation
→ fingerprint-bound PaperCard review and publication
→ deterministic lexical retrieval over formal PaperCards
→ planned Agentic RAG
```

## Data layers

- **Source layer:** original PDFs and registry metadata.
- **Derived evidence layer:** extraction, segmentation, visual candidates, and
  page-source manifests.
- **Reviewed evidence layer:** visual adjudication and approved promotions.
- **Knowledge layer:** private PaperCard drafts, review ledger, published cards,
  and publication provenance.
- **Retrieval layer:** private rebuildable lexical index over published/trusted
  PaperCards, deterministic ranking, strict metadata filters, and evidence
  back-links.
- **Application layer:** agents, evaluation, API, and UI; later work.

## Authority and immutability

The original PDF page remains the highest-authority source for formulas, tables,
diagrams, and code. Model output never silently overwrites source extraction.
Promotion and publication create new artifacts and preserve their inputs.

Operational status caches may be rebuilt. Append-only review ledgers and exact
fingerprint bindings are the audit sources of truth.

## LLM routing

Profiles select text and vision providers independently:

```text
openai            text OpenAI       vision OpenAI
deepseek_qwen     text DeepSeek     vision Qwen
qwen              text Qwen         vision Qwen
third_party_codex text Codex CLI    vision Codex CLI
```

There is no silent provider fallback. Third-party Codex transport delegates
provider configuration to the user's local Codex CLI settings.

## PaperCard publication boundary

A generated card remains private with `review_status=draft`. PR22 publishes only
when the current draft bytes have an effective human approval and all current
source checks pass. The published card is a new model copy with
`review_status=published`; draft and evidence artifacts remain unchanged.

## Lexical retrieval boundary

PR23 indexes only cards whose current `review_status` is `published` or `trusted`.
The index is a private, rebuildable cache under `data/private/retrieval`. It is
bound to a deterministic corpus fingerprint and retrieval configuration hash.
Search refuses missing or stale indexes rather than silently querying obsolete
knowledge. Ranking is deterministic and returns field contributions plus method
evidence back-links; no embedding provider is required.
