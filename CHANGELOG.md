# Changelog

This changelog follows the actual merged PR sequence. See
`docs/project-history.md` for fuller context.

## Unreleased — PR22

### Added

- Fingerprint-bound PaperCard review actions: list, show, approve, reject,
  request correction, and add note.
- Deterministic source/evidence verification and risk reports.
- Append-only private JSONL/CSV card-review ledger.
- Explicit human publication into the existing PaperCard repository.
- Private immutable publication provenance and idempotent publication reuse.
- Independent `published=yes|no` status for the exact current draft in review
  listings and JSON summaries.
- `AGENTS.md`, documentation index, PR1–PR21 history, roadmap, architecture,
  security guidance, PR template, and PowerShell context exporter.

### Security

- Automated-verifier events cannot authorize publication.
- Changed draft/source fingerprints invalidate effective approval.
- Approval requires explicit acknowledgement of current draft warnings.
- Local formal PaperCards under `data/cards/` are Git-ignored to prevent private
  paper-derived knowledge from entering the public repository.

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
