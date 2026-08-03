# OpenAI selected-page visual enhancement

PR #15 adds a cost-bounded, dry-run-first workflow for deriving reviewable
text, formulas, tables, code, and page summaries from pages already selected by
the deterministic visual-review queue.

## Safety boundary

The workflow never replaces the original PDF, the page-aware extraction JSON,
or deterministic segmentation artifacts. A visual result is a separate derived
evidence artifact. Exact formulas, table values, diagrams, and code remain
subject to verification against the original PDF page.

The default command is a dry run. It loads the private queue and prints at most
five selected page IDs. It does not resolve `OPENAI_API_KEY`, render a page, or
send a network request. A billable request requires the explicit `-Execute`
switch.

## Private outputs

Rendered pages:

    data/private/rendered_pages/pdf/<document_id>/page_<NNNN>.png

Derived evidence:

    data/private/visual_enhancements/pdf/<document_id>/page_<NNNN>.json

Each evidence artifact records:

- document ID and original PDF page number;
- source PDF path and SHA-256;
- extraction artifact path and SHA-256;
- rendered PNG path, SHA-256, dimensions, and DPI;
- provider, model, prompt version, image detail, and request IDs;
- attempts, latency, and token usage;
- structured transcription, LaTeX blocks, tables, code, warnings, confidence,
  and review requirement.

All of these outputs remain under `data/private/` and must not be committed.

## Model and cost defaults

The initial development profile uses:

    provider: openai
    endpoint: https://api.openai.com/v1/responses
    model: gpt-5.6-luna
    image detail: high
    DPI: 144
    maximum selected pages: 5
    maximum output tokens per page: 2048

The CLI enforces a hard maximum of 25 selected pages per invocation. The
recommended first paid smoke test uses exactly one explicitly selected queue
item.

## Dry run

    .\scripts\enhance_visual_review_pages.ps1 `
      -PrivateRoot "data/private" `
      -MaxPages 5

The selection order is deterministic. Pages with invalid-Unicode evidence are
prioritized, followed by other pending pages. Within the Unicode group, pages
with more replacement characters are processed first.

## First paid smoke test

Configure secrets only in the current process or the untracked project-root
`.env` file. Process environment variables take precedence over `.env`.

A root `.env` can contain:

    CUMCM_LLM_PROVIDER=openai
    CUMCM_LLM_MODEL=gpt-5.6-luna
    CUMCM_LLM_BASE_URL=https://api.openai.com/v1
    CUMCM_LLM_API_KEY_ENV=OPENAI_API_KEY
    CUMCM_LLM_DEFAULT_MAX_OUTPUT_TOKENS=2048
    OPENAI_API_KEY=<local-secret>

Alternatively, set the key only for the current PowerShell process:

    $env:OPENAI_API_KEY = "<local-secret>"

Then explicitly select one queue item:

    .\scripts\enhance_visual_review_pages.ps1 `
      -PrivateRoot "data/private" `
      -QueueItemId "visual_document_2024_b159_page_0001" `
      -MaxPages 1 `
      -Execute

Do not start with all 134 pages. Inspect the derived JSON, compare it with the
original page, and review reported token usage before increasing the batch.

## Queue transitions

A successful high- or medium-confidence result without warnings becomes
`completed`. Low-confidence output, explicit warnings, or a model-declared
review requirement becomes `needs_review`. Source identity changes, rendering
failures, provider errors, incomplete responses, and refusals become `failed`
for that page only.

A matching existing artifact is reused without another provider request when
source hash, extraction hash, prompt version, model, image detail, and DPI are
unchanged.

## Provider boundary

The portable LLM request now supports image inputs and strict JSON Schema.
DeepSeek continues to support text only and rejects image requests explicitly.
OpenAI uses the Responses API for image input and strict structured output.
Tests inject fake transports and providers; CI sends no API requests.
## Qwen alternative

The official OpenAI Responses adapter remains available. PR #15 also supports
an official Qwen vision provider through Alibaba Cloud Model Studio's
OpenAI-compatible Chat Completions endpoint. The default local visual command
now selects `qwen3.7-flash` with an 8192-token output limit; pass `-Provider openai` to use the retained
OpenAI adapter when an official OpenAI API key is available.

Qwen results retain `provider=qwen` provenance and are never represented as
OpenAI results. See `docs/qwen-visual-enhancement.md` for configuration,
regional endpoint guidance, the public synthetic probe, and the current OCR
boundary.
