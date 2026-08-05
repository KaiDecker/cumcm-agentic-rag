# Changelog

This changelog follows the actual merged PR sequence. See
`docs/project-history.md` for fuller context.

## Unreleased — PR23

### Added

- Deterministic BM25-style lexical retrieval over formal PaperCards.
- Unicode NFKC/casefold normalization with Chinese run and bigram tokens.
- Field-weighted ranking with per-field score contributions.
- Metadata filters for year, historical simulation cutoff, contest, problem,
  paper kind, evidence level, and method name.
- Method evidence back-links in search results.
- Private fingerprinted index with `build`, `status`, stale detection, atomic
  updates, and idempotent reuse.
- PowerShell retrieval commands and synthetic regression tests.

### Security

- Retrieval indexes only `published` or `trusted` cards.
- Draft, reviewed-but-unpublished, and archived cards remain outside retrieval.
- Search refuses missing or stale indexes.
- The rebuildable index remains under `data/private/`.

## 2026-08-05

- **PR22 `8af2d33`:** added fingerprint-bound PaperCard human review, explicit
  publication, independent publication status, private runtime-card protection,
  and project documentation reconstruction. Local validation reached 342 tests,
  and the GitHub Python quality gate passed before merge.

## 2026-08-04

- **PR21 `b0a36f8`:** generated private PaperCard drafts from current
  segmentation with exact chunk evidence and source hashes.
- **PR20 `0ac3a4d`:** rebuilt segmentation from one resolved source per page,
  preferring current approved promotions.
- **PR19 `fbc3ab9`:** promoted current fingerprint-matched, human-approved visual
  page text without overwriting source artifacts.
- **PR18 `cecb08b`:** added append-only visual human adjudication and stale
  decision detection.

## 2026-08-03

- **PR17 `990a72d`:** added generic third-party Codex CLI transport.
- **PR16 `9ec5106`:** added independent text/vision capability routing.
- **PR15 `1956015`:** added OpenAI and Qwen visual enhancement.

## 2026-08-02

- **PR14 `39c6974`:** added provider-neutral LLM abstraction and DeepSeek text
  adapter.
- **PR13 `8ada89f`:** added deterministic visual-review queue.
- **PR12 `92e9b33`:** added PDF manifest workflow.

## 2026-08-01

- **PR11 `65a8b6d`:** added deterministic paper segmentation.
- **PR10 `226e209`:** added PDF corpus audit.

## 2026-07-31

- **PR9 `4b03e23`:** updated project handoff after the PDF pipeline.
- **PR8 `3dc76b3`:** added private PDF ingestion pipeline.
- **PR7 `c20969e`:** added page-aware PDF extraction.
- **PR6 `8bed507`:** added source document registry.
- **PR5 `d3d2ee1`:** added JSON PaperCard repository.

## 2026-07-30

- **PR4 `160ba18`:** added project handoff guide.
- **PR3 `6570e14`:** added PaperCard domain models.
- **PR2 `3d341cd`:** added Python quality-gate workflow.
- **PR1 `3334f23`:** added typed configuration and structured logging.
- **Initialization `8e3da8a`:** created the project structure.
