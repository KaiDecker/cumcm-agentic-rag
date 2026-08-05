# PaperCard review and publication

PR22 introduces the trust boundary between private model-generated PaperCard
candidates and the formal card repository.

## Flow

```text
current private PaperCard draft
→ deterministic source and evidence verification
→ append-only review event bound to exact draft bytes
→ explicit human approval
→ fresh verification at publication time
→ public PaperCard with review_status=published
→ private immutable publication provenance
```

There is no automatic publication in PR22. An event with
`decision_source=automated_verifier` may be recorded for future comparison, but
`publish` accepts only `human` or `human_override` approval.

## Storage

Private records remain under `data/private`:

```text
card_drafts/papers/<document_id>.json
card_reviews/papers/ledger.jsonl
card_reviews/papers/ledger.csv
card_publications/papers/<document_id>.json
```

Published cards use the existing repository:

```text
data/cards/papers/competition/<year>/<card_id>.json
data/cards/papers/academic/<year>/<card_id>.json
```

The review ledger is the source of truth. CSV is a human-readable projection.
Draft, segmentation, manifest, and review artifacts are not modified by
publication. `data/cards/` is a local formal knowledge store derived from private
sources and is Git-ignored; “published” means accepted by the application, not
published to the public Git repository.

## Commands

List current drafts, review state, and the independent publication flag:

```powershell
.\scripts\review_paper_cards.ps1 list
.\scripts\review_paper_cards.ps1 list --state stale
```

Example output:

```text
approved               document_demo published=yes events=1 warnings=0
```

`published=yes` is true only when the exact current draft fingerprint matches a
valid publication record and the corresponding formal card still matches its
recorded hash.

Inspect a draft, its content, warnings, and deterministic checks:

```powershell
.\scripts\review_paper_cards.ps1 show document_demo
.\scripts\review_paper_cards.ps1 show document_demo --json
```

Record decisions:

```powershell
.\scripts\review_paper_cards.ps1 approve document_demo `
    --reviewer "local-reviewer" `
    --note "Compared methods and evidence anchors with the source." `
    --acknowledge-all-warnings

.\scripts\review_paper_cards.ps1 reject document_demo `
    --reviewer "local-reviewer" `
    --note "The summary overstates the reported validation."

.\scripts\review_paper_cards.ps1 request-correction document_demo `
    --reviewer "local-reviewer" `
    --note "One method lacks current chunk evidence."

.\scripts\review_paper_cards.ps1 add-note document_demo `
    --reviewer "local-reviewer" `
    --note "Checked pages 5 and 8."
```

Publish only after a current effective human approval:

```powershell
.\scripts\review_paper_cards.ps1 publish document_demo
```

Commands use private and public roots explicitly when needed:

```powershell
.\scripts\review_paper_cards.ps1 list `
    -PrivateRoot "data/private" `
    -CardRoot "data/cards"
```

## Fingerprint binding

Every review event records:

- exact current draft artifact SHA-256;
- embedded PaperCard payload SHA-256;
- draft ID;
- current segmentation artifact SHA-256;
- current segmentation input manifest ID;
- verification policy version and deterministic checks;
- risk score, warnings, reviewer, decision source, notes, and timestamp.

A changed draft becomes `stale` relative to old decisions. Publication repeats
all deterministic checks and rejects changed segmentation, changed manifest,
unknown chunk IDs, invalid method evidence, missing publication fields, warning
acknowledgement mismatch, and non-human approval.

## Warning policy

Warnings do not automatically prove that a draft is wrong, but approval must
acknowledge every current warning in exact order. The convenient switch
`--acknowledge-all-warnings` means “the reviewer has read the warnings”, not “the
system has proven them harmless”.

## Idempotency and failures

Repeating an identical review command reuses the same deterministic event ID and
does not append a duplicate. Repeating publication with unchanged current
sources and the same approval returns `reused`.

A public card without matching private publication provenance is treated as a
conflict. PR22 does not overwrite it. If provenance writing fails after the card
is first written, the service removes that newly written card before returning
the error.

## Verification boundary

The deterministic verifier checks structural and provenance invariants. It does
not prove that natural-language claims are semantically correct. The human
reviewer remains responsible for comparing important claims, numbers, formulas,
and method descriptions with the cited evidence and original PDF.

## Automated tests

Tests use synthetic temporary artifacts only and cover:

- passing source verification;
- approval notes and warning acknowledgement;
- event idempotency;
- missing method evidence;
- stale approval after draft replacement;
- rejection of automated-verifier publication;
- publication creation and reuse;
- source changes after approval.
