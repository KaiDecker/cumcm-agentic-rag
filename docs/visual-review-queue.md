# PDF visual-review queue

The visual-review queue records PDF pages that may benefit from later OCR or
multimodal processing. Queue generation is deterministic and does not call an
external model.

## Inputs

The generator reads the registered uploaded-PDF records and page-aware
extraction artifacts beneath `data/private/`.

A page enters the queue when it is classified as:

- `sparse_text`;
- `image_only`;
- `empty`;
- `error`;
- or its extraction warnings report invalid Unicode surrogate replacement.

Empty pages are retained for auditability but are automatically marked
`skipped`, so a later paid API workflow does not submit them.

## Outputs

The canonical private queue and its human-readable view are:

    data/private/visual_review/pdf/queue.jsonl
    data/private/visual_review/pdf/queue.csv

Each item contains the document and page identity, source and extraction
SHA-256 hashes, issue types, page diagnostics, lifecycle status, and optional
resolution metadata. These files contain private source paths and must not be
committed.

## Merge behavior

Queue identity is `document_id + page_number`.

Repeated generation:

- adds newly detected pages as `pending`;
- preserves existing human or model statuses when the source and extraction
  hashes are unchanged;
- resets changed detections to `pending`;
- marks disappeared detections as `resolved`;
- leaves unselected documents unchanged during a selective run.

This permits a newly uploaded PDF to join the queue after normal registration
and extraction without rebuilding or losing the history of existing items.

## Windows usage

Scan all extraction artifacts:

    .\scripts\generate_visual_review_queue.ps1 `
      -PrivateRoot "data/private"

Scan only newly added documents:

    .\scripts\generate_visual_review_queue.ps1 `
      -PrivateRoot "data/private" `
      -DocumentId "document_2024_b999"

Exclude empty pages entirely:

    .\scripts\generate_visual_review_queue.ps1 `
      -PrivateRoot "data/private" `
      -ExcludeEmptyPages

## Downstream boundary

This queue only selects and tracks pages. Page rendering, OCR, OpenAI
multimodal calls, formula-to-LaTeX conversion, and human approval belong to
later milestones. Model output must be stored as derived evidence and must not
overwrite the original extraction artifact.
