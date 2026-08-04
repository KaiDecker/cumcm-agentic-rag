# Segmentation-aware PaperCard drafts

## Purpose

This workflow turns the current, provenance-validated paper segmentation into a
private `PaperCard` draft.

The repository already defines the `PaperCard` data model and public card
repository. Model-generated content must not be written directly into that
published repository, because a structurally valid model response is not the
same as a reviewed knowledge artifact.

PR21 therefore introduces a private staging boundary:

```text
current promotion-aware segmentation
→ deterministic evidence selection
→ structured text-model generation
→ private PaperCard draft
→ later human review and publication
```

## Inputs

One document is eligible only when all of the following agree:

- the registered source is an uploaded PDF with a SHA-256 fingerprint;
- the segmentation belongs to the same registered document;
- the segmentation PDF fingerprint matches the registry;
- the PR20 segmentation-input manifest belongs to the same document;
- the manifest page count matches the segmentation page count;
- the segmentation input fingerprint matches the manifest's resolved page-text
  fingerprint;
- competition metadata is either complete or absent, rather than partially
  populated.

This means a draft cannot silently reuse chunks from an older segmentation
version.

## Evidence selection

Sending every chunk from a long paper may exceed the model context or create
unnecessary cost. The generator therefore selects chunks deterministically.

High-priority sections include:

- title, abstract, and keywords;
- problem restatement, analysis, and assumptions;
- data preprocessing, model establishment, and model solution;
- validation, sensitivity analysis, evaluation, results, and conclusions.

References and appendices have the lowest priority. Selected evidence must fit
within `MaxInputCharacters`; oversized chunks are not silently truncated. The
dry-run output reports included chunks, selected evidence characters, omitted
chunks, and the number of promoted pages already present in the segmentation.

The model is instructed to treat paper text as untrusted evidence rather than
instructions. Every generated method mention must cite one or more exact chunk
IDs. The service rejects unknown chunk references and converts accepted chunk
IDs into page-aware evidence locations.

## Private artifact

Current drafts are stored under:

```text
data/private/card_drafts/papers/<document_id>.json
```

A draft records:

- the embedded `PaperCard` with `review_status=draft`;
- the embedded card payload SHA-256;
- the exact segmentation artifact path and SHA-256;
- the PR20 segmentation-input manifest identity;
- the resolved extraction fingerprint;
- the number of approved visual pages already used by segmentation;
- prompt version and generation-input SHA-256;
- included chunk IDs and omitted chunk count;
- provider, model, request ID, token usage, and generation time;
- input and output limits that participate in currentness.

The deterministic draft identity changes when the segmentation, manifest,
prompt, provider, model, selected chunks, input limit, output limit, or prompt
content changes.

## Dry-run first

Preview selected inputs without calling a model or writing a draft:

```powershell
.\scripts\generate_paper_card_drafts.ps1 `
  -DocumentId @("document_demo_alpha") `
  -Profile deepseek_qwen
```

The default selection limit is two documents. Explicitly selecting more than the
limit fails instead of silently truncating the request.

## Execute

Model generation and private draft writing require explicit execution:

```powershell
.\scripts\generate_paper_card_drafts.ps1 `
  -DocumentId @("document_demo_alpha") `
  -Profile deepseek_qwen `
  -Execute
```

Execution may consume provider tokens and incur cost. API secrets are resolved
only by the existing provider layer and are never written into draft artifacts.

## Reuse and replacement

When the complete generation identity is unchanged, the existing draft is
reused without another model call.

When an existing draft is stale, execution fails unless replacement is
explicitly authorized:

```powershell
.\scripts\generate_paper_card_drafts.ps1 `
  -DocumentId @("document_demo_alpha") `
  -Profile deepseek_qwen `
  -Overwrite `
  -Execute
```

Before replacement, the old validated draft is archived under:

```text
data/private/card_drafts/papers/history/<document_id>/<draft_id>.json
```

The history archive prevents a changed model, prompt, limit, or segmentation
from erasing the previous generated artifact.

## Safety boundary

This workflow does not:

- modify PDFs, extraction artifacts, visual evidence, reviews, promotions, or
  segmentation;
- publish cards into `data/cards/papers`;
- add drafts to a retrieval index;
- mark model output as reviewed, published, or trusted;
- place private draft content in Git.

A later stage must provide explicit human review and publication before any card
can enter normal RAG retrieval.

<!-- BEGIN PR21 QUALITY -->
## Development validation

The patch application completed the repository quality gate:

```text
Ruff format: passed
Ruff lint: passed
mypy: passed
pytest: 329 passed
git diff --check: passed
```

The unit suite covers provenance mismatch rejection, strict evidence budgets,
chunk-level method citations, private artifact integrity, deterministic reuse,
explicit stale replacement, and archival of replaced drafts.
<!-- END PR21 QUALITY -->

<!-- BEGIN PR21 CODEX COMPATIBILITY -->
## Third-party Codex request compatibility

The generic Codex CLI bridge does not expose a portable `temperature` control.
PaperCard draft generation therefore omits that field for
`third_party_codex`, allowing the bridge to use its own model defaults.

Providers with portable temperature support continue to receive
`temperature=0` for deterministic structured drafting.

A regression test verifies both behaviors so future card-generation changes do
not reintroduce the rejected Codex request.
<!-- END PR21 CODEX COMPATIBILITY -->

<!-- BEGIN PR21 PROMOTED PAGE CITATION AUDIT -->
## Promoted-page citation audit

A promoted page can participate in card generation without being selected as a
final `methods_used` evidence location. These are different facts:

```text
included in generation input
≠ selected as final method evidence
```

Generated draft artifacts now record:

- `promoted_page_numbers`
- `cited_promoted_page_numbers`
- `uncited_promoted_page_numbers`

An uncited promoted page produces a review warning, not a generation failure.
The page may contain supporting detail that was included in the model context
but was not needed for the final method inventory.

The command also prints a live audit after create, replace, or reuse. Draft
artifacts written before these fields were introduced remain readable; reusing
them still prints the live audit without another model call.
<!-- END PR21 PROMOTED PAGE CITATION AUDIT -->

<!-- BEGIN PR21 PRIVATE ACCEPTANCE -->
## Private acceptance results

The private-corpus acceptance used two affected documents without publishing
their identifiers, titles, content, page numbers, hashes, or generated cards.

Verified behavior:

- both current segmentation artifacts were accepted as complete card-generation
  inputs;
- all selected chunks entered generation and no chunk was omitted;
- both PaperCard drafts were created successfully with `review_status=draft`;
- each draft contained a non-empty summary, problem types, method inventory,
  method purposes, evidence locations, provider metadata, and source bindings;
- one unchanged rerun reused the existing draft without another model call;
- one promoted page was selected as final method evidence;
- one promoted page entered model context but was not selected as final method
  evidence, producing the intended citation-audit warning;
- no draft was published to the card repository or RAG;
- private drafts remained under `data/private` and were ignored by Git.

Repository validation after the compatibility and citation-audit fixes:

```text
Ruff format: passed
Ruff lint: passed
mypy: passed for 105 source files
pytest: 329 passed
git diff --check: passed
```
<!-- END PR21 PRIVATE ACCEPTANCE -->
