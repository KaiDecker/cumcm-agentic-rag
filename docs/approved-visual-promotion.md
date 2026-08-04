# Approved visual-page promotion

This stage turns a current, human-approved visual artifact into a private page-text artifact that later ingestion stages can consume.

It does **not** call a model and does **not** modify:

- the original PDF;
- the extracted-text JSON;
- the rendered PNG;
- the visual-enhancement JSON;
- the append-only review ledger.

## Eligibility

A page is promotable only when all of the following are true:

1. the visual-review queue cache is `approved`;
2. the effective current review is `approved`;
3. the approval event SHA-256 matches the current visual artifact bytes;
4. the visual artifact still matches the source PDF and extraction identities;
5. the extraction artifact hash still matches the queue record.

An old approval becomes `stale` after the visual artifact changes and cannot be promoted.

## Output

Current promoted pages are written under:

```text
promoted_pages/pdf/<document_id>/page_<NNNN>.json
```

Each artifact keeps:

- original extracted page text and page status;
- promoted Markdown;
- source, extraction, and visual artifact SHA-256 values;
- approval event ID, reviewer, and review time;
- provider, model, prompt version, confidence, summary, and warnings.

The original extraction is deliberately retained beside the approved visual text so later consumers can explain why the promotion was needed.

## Dry run

```powershell
.\scripts\promote_approved_visual_pages.ps1
```

The default mode only validates and lists eligible pages.

Limit the plan to one queue item:

```powershell
.\scripts\promote_approved_visual_pages.ps1 `
  -QueueItemId "visual_document_demo_001_page_0001" `
  -MaxPages 1
```

## Execute

```powershell
.\scripts\promote_approved_visual_pages.ps1 -Execute
```

A repeated execution reuses an identical promotion. If a newly approved artifact has different provenance, the stable current-page file is atomically replaced while the visual review ledger continues to preserve the earlier history.

## Safety boundary

A promoted file must not be trusted merely because it exists. Future downstream readers must validate its recorded visual SHA-256 and approval event against the current visual artifact and review ledger. PR19 creates the typed promotion artifact; downstream segmentation integration belongs to a later change.
<!-- BEGIN SEGMENTATION RELATIONSHIP -->
## Relationship with existing segmentation

The repository already contains segmentation artifacts produced from ordinary
PDF extraction. Those existing segments remain the historical baseline, but
pages with broken extraction can still contain garbled text or missing formulas.

PR19 does not rewrite or regenerate existing segmentation artifacts. It only
creates a trusted page-text candidate after the visual result has passed
fingerprint-bound human approval.

The intended later behavior is:

```text
page without a current valid promotion
→ use ordinary extracted page text

page with a current valid promotion
→ prefer promoted_markdown
```

After downstream segmentation support is added, documents containing promoted
pages must be explicitly segmented again. Existing segment files do not improve
automatically merely because a promotion file now exists.

Keeping promotion and segmentation separate provides a reviewable boundary:
PR19 proves which page text is allowed downstream, while a later change controls
when affected documents are rebuilt.
<!-- END SEGMENTATION RELATIONSHIP -->
