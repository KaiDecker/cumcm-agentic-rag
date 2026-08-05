# OpenAI 选页视觉增强 / OpenAI Selected-Page Visual Enhancement

<!-- lang: zh-CN -->
## 中文

### 安全边界

OpenAI 选页视觉增强只处理确定性视觉队列已经选中的页面。结果是独立派生证据，不替换 PDF、逐页提取或旧分段；公式、表格、图和代码仍需对照原始页面。默认 dry run 不解析密钥、不渲染、不联网；`-Execute` 才产生费用。

### 私有输出与成本限制

渲染 PNG 和结构化视觉 JSON 均位于 `data/private/`，记录源/提取/图像哈希、DPI、提供商、模型、提示版本、请求 ID、usage、转录、LaTeX、表格、代码、警告、置信度和复核需求。命令限制页数和每页输出 token，第一次付费测试应只选一页。

### 队列转换与复用

高/中置信且无警告可 completed；低置信、警告或模型要求复核进入 needs_review；来源变化、渲染/提供商/响应失败成为 failed。输入身份和配置一致时复用已有产物。

### 提供商边界

OpenAI Responses 支持图像和严格 schema；DeepSeek 文本适配器拒绝图像。Qwen 是独立官方替代，必须保留 `provider=qwen` 来源，不能表示为 OpenAI。

### 命令与配置示例

以下代码块保持机器可执行形式，不翻译标识符：

    data/private/rendered_pages/pdf/<document_id>/page_<NNNN>.png
    data/private/visual_enhancements/pdf/<document_id>/page_<NNNN>.json
    provider: openai
    endpoint: https://api.openai.com/v1/responses
    model: gpt-5.6-luna
    image detail: high
    DPI: 144
    maximum selected pages: 5
    maximum output tokens per page: 2048
    .\scripts\enhance_visual_review_pages.ps1 `
      -PrivateRoot "data/private" `
      -MaxPages 5
    CUMCM_LLM_PROVIDER=openai
    CUMCM_LLM_MODEL=gpt-5.6-luna
    CUMCM_LLM_BASE_URL=https://api.openai.com/v1
    CUMCM_LLM_API_KEY_ENV=OPENAI_API_KEY
    CUMCM_LLM_DEFAULT_MAX_OUTPUT_TOKENS=2048
    OPENAI_API_KEY=<local-secret>
    $env:OPENAI_API_KEY = "<local-secret>"
    .\scripts\enhance_visual_review_pages.ps1 `
      -PrivateRoot "data/private" `
      -QueueItemId "visual_document_demo_page_0001" `
      -MaxPages 1 `
      -Execute

---

<!-- lang: en -->
## English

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
      -QueueItemId "visual_document_demo_page_0001" `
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
