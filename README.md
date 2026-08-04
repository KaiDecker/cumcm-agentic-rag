

<!-- visual-review-adjudication -->
## Visual-enhancement review

Model-derived PDF page artifacts remain private and require explicit human
review before they can feed later canonical evidence.

```powershell
.\scripts\review_visual_enhancements.ps1 list

.\scripts\review_visual_enhancements.ps1 show `
  <queue_item_id>

.\scripts\review_visual_enhancements.ps1 approve `
  <queue_item_id> `
  --reviewer "local-reviewer"
```

Review events are bound to the exact visual-artifact SHA-256 and stored under
`data/private/visual_reviews/pdf/`. See
`docs/visual-review-adjudication.md`.
## Approved visual-page promotion

After a visual page is fingerprint-matched and human-approved, create a private downstream page-text artifact with a dry run first:

```powershell
.\scripts\promote_approved_visual_pages.ps1
.\scripts\promote_approved_visual_pages.ps1 -Execute
```

The command does not call a model or overwrite the original extraction. See `docs/approved-visual-promotion.md`.

<!-- BEGIN APPROVED VISUAL WORKFLOW -->
## Current ingestion and visual-evidence workflow

The repository already supports ordinary PDF ingestion, text extraction,
segmentation, knowledge-card processing, multiple LLM providers, visual page
enhancement, fingerprint-bound human review, and promotion of approved visual
results.

The current evidence flow is:

```text
PDF
→ ordinary text extraction
→ extraction-quality diagnostics
→ visual review queue for suspicious pages
→ selected page rendering
→ visual-model transcription
→ human adjudication bound to the artifact SHA-256
→ promotion of the current approved visual text
→ downstream segmentation and RAG integration
```

### Why promoted pages exist

The three page representations serve different purposes:

```text
extracted_text
= the original parser output; it may contain garbled text but remains evidence

visual_enhancements
= model-generated candidate transcriptions; they are not trusted automatically

promoted_pages
= current visual text that passed human approval and fingerprint validation
```

Promotion never overwrites the original extraction or visual artifact. It
creates a separate, traceable page record under:

```text
data/private/promoted_pages/pdf/<document_id>/page_<NNNN>.json
```

A page is eligible only when its queue status is `approved`, its effective
review is `approved`, and the review event SHA-256 matches the current visual
artifact.

### Existing segmentation and re-segmentation

Segmentation already existed before promoted pages were introduced. Existing
segment artifacts were created from ordinary PDF extraction and remain the
historical baseline.

Creating a promotion file does **not** modify or regenerate old segments.
Those old segments do not improve automatically.

The intended downstream rule is:

```text
page without a current valid promotion
→ use ordinary extracted page text

page with a current valid promotion
→ prefer promoted_markdown
```

After downstream integration is implemented, documents containing promoted
pages must be explicitly segmented again so the approved visual text can enter
new segment and retrieval artifacts.

### Review approved visual results

```powershell
.\scripts\review_visual_enhancements.ps1 list
.\scripts\review_visual_enhancements.ps1 show "<queue_item_id>"
```

Available decisions:

```powershell
.\scripts\review_visual_enhancements.ps1 approve "<queue_item_id>" --reviewer "<name>"
.\scripts\review_visual_enhancements.ps1 reject "<queue_item_id>" --reviewer "<name>" --note "<reason>"
.\scripts\review_visual_enhancements.ps1 request-correction "<queue_item_id>" --reviewer "<name>" --note "<reason>"
.\scripts\review_visual_enhancements.ps1 add-note "<queue_item_id>" --reviewer "<name>" --note "<note>"
```

Review history is append-only. When a visual artifact changes, old decisions
remain visible for audit purposes but become `stale` for the new SHA-256.

### Promote approved pages

Preview without writing files:

```powershell
.\scripts\promote_approved_visual_pages.ps1
```

Create or reuse promotion files:

```powershell
.\scripts\promote_approved_visual_pages.ps1 -Execute
```

The command does not call a model. Repeating it with unchanged sources reuses
the existing promotion instead of producing duplicates.

### Private-data boundary

PDFs, rendered images, visual artifacts, review ledgers, and promotion files
belong under `data/private` and must not be committed. Public documentation and
tests should use fictional document identifiers rather than private corpus
titles, hashes, or real review identifiers.

### Validation

Current PR19 development baseline:

```text
Ruff format: passed
Ruff lint: passed
mypy: passed
pytest: 329 passed
```

Related documentation:

- `docs/visual-review-queue.md`
- `docs/visual-review-adjudication.md`
- `docs/approved-visual-promotion.md`
- `docs/PROJECT_HANDOFF.md`
<!-- END APPROVED VISUAL WORKFLOW -->

<!-- BEGIN PROMOTION AWARE SEGMENTATION -->
## Promotion-aware segmentation

Extraction problems occur before segmentation, so earlier chunks can already
contain garbled text or missing formulas. Current approved visual text must not
be appended beside those old chunks because that would place broken and
corrected versions into retrieval together.

PR20 resolves exactly one source for every page and then rebuilds the affected
document:

```text
page without a current valid promotion
→ ordinary extracted text

page with a current valid promotion
→ promoted_markdown

stale or invalid promotion
→ ordinary extracted text plus an explicit warning
```

Preview without writing:

```powershell
.\scripts\segment_pdf_corpus.ps1 `
  -DocumentId "document_demo_001" `
  -UseApprovedVisualPromotions `
  -DryRun
```

Explicitly replace an old segmentation artifact:

```powershell
.\scripts\segment_pdf_corpus.ps1 `
  -DocumentId "document_demo_001" `
  -UseApprovedVisualPromotions `
  -Overwrite
```

Page-source provenance is stored under
`data/private/segmentation_inputs/pdf/`. Original extraction, visual,
adjudication, and promotion evidence is not modified. This stage rebuilds
sections and chunks only; knowledge cards and retrieval indexes are rebuilt in
a later downstream stage.

See `docs/promotion-aware-segmentation.md`.
<!-- END PROMOTION AWARE SEGMENTATION -->

<!-- BEGIN PRIVATE PAPERCARD DRAFTS -->
## Private PaperCard draft generation

Current promotion-aware segmentation can now be converted into private,
review-required `PaperCard` drafts.

```text
current segmentation
→ deterministic evidence-chunk selection
→ structured text-model generation
→ private draft bound to segmentation provenance
→ later human review and publication
```

Preview without calling a model:

```powershell
.\scripts\generate_paper_card_drafts.ps1 `
  -DocumentId @("document_demo_alpha") `
  -Profile deepseek_qwen
```

Only explicit `-Execute` calls the selected text model. Current drafts are kept
under `data/private/card_drafts/papers`; replacing a stale draft requires
`-Overwrite`, and the previous validated draft is archived in private history.
Drafts are not written to the public card repository and are not available to
RAG retrieval until a later human-review and publication stage.

Detailed behavior: `docs/segmentation-aware-card-drafts.md`.

Current repository quality baseline: `pytest: 329 passed`.
<!-- END PRIVATE PAPERCARD DRAFTS -->
