# Qwen 选页视觉增强 / Qwen Selected-Page Visual Enhancement

<!-- lang: zh-CN -->
## 中文

### 提供商配置与能力

Qwen 视觉增强通过阿里云 Model Studio 的 OpenAI 兼容 Chat Completions 端点实现，但来源记录为 `qwen`。配置包括模型、区域端点、密钥环境变量、输出 token 和图像能力；不能把兼容协议误写成官方 OpenAI。

### 根 `.env` 与公开探测

本地未跟踪 `.env` 可配置 `deepseek_qwen` 或 `qwen` profile。公开合成探测只使用可分发图片并显式执行，用于验证端点、结构化输出和 usage，不读取私人 PDF。

### 私有页面工作流

真实页面必须来自视觉队列，默认 dry run，显式 `-Execute` 后产物进入 `data/private/visual_enhancements`。结果仍需人工裁决，不能直接替换提取或发布卡片。

### 在线验收

在线结果只记录匿名成功/失败、模型/区域、延迟和 usage；私人页面、标题、ID、哈希与模型正文保持本地。

### 命令与配置示例

以下代码块保持机器可执行形式，不翻译标识符：

    provider: qwen
    model: qwen3.7-flash
    API family: OpenAI-compatible Chat Completions
    default base URL: https://dashscope.aliyuncs.com/compatible-mode/v1
    endpoint: https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions
    key environment: DASHSCOPE_API_KEY
    CUMCM_LLM_PROVIDER=qwen
    CUMCM_LLM_MODEL=qwen3.7-flash
    CUMCM_LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
    CUMCM_LLM_API_KEY_ENV=DASHSCOPE_API_KEY
    CUMCM_LLM_TIMEOUT_SECONDS=120
    CUMCM_LLM_MAX_ATTEMPTS=2
    CUMCM_LLM_DEFAULT_MAX_OUTPUT_TOKENS=8192
    DASHSCOPE_API_KEY=<local-secret>
    .\scripts\smoke_test_qwen.ps1
    .\scripts\smoke_test_qwen.ps1 -Execute
    .\scripts\enhance_visual_review_pages.ps1 `
      -Provider qwen `
      -PrivateRoot "data/private" `
      -QueueItemId "visual_document_demo_page_0016" `
      -MaxPages 1 `
      -RetryFailed
    .\scripts\enhance_visual_review_pages.ps1 `
      -Provider qwen `
      -PrivateRoot "data/private" `
      -QueueItemId "visual_document_demo_page_0016" `
      -MaxPages 1 `
      -RetryFailed `
      -Execute
    model: qwen3.7-flash
    maximum output tokens: 8192

---

<!-- lang: en -->
## English

PR #15 keeps the official OpenAI Responses adapter and adds an official
Alibaba Cloud Model Studio Qwen vision adapter. The default local visual
profile is Qwen because it is the provider currently available for online
acceptance.

## Provider profile

The initial Qwen profile uses:

    provider: qwen
    model: qwen3.7-flash
    API family: OpenAI-compatible Chat Completions
    default base URL: https://dashscope.aliyuncs.com/compatible-mode/v1
    endpoint: https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions
    key environment: DASHSCOPE_API_KEY

Alibaba Cloud recommends workspace-specific domains where available. Override
`CUMCM_LLM_BASE_URL` with the domain shown by the Model Studio workspace for
the API key's region. API keys and endpoints are region-specific.

## Capability boundary

The adapter declares:

| Capability | Current Qwen profile |
|---|---:|
| Text input | Yes |
| PNG/JPEG/WebP/GIF image input | Yes |
| JSON-object output | Yes |
| Strict server-side JSON Schema | No |
| Client-side Pydantic validation | Yes |
| Thinking mode | Disabled |

`generate_structured` sends JSON-object mode, embeds the requested JSON Schema
in the system instruction, and validates the returned object locally with
Pydantic. A malformed or schema-incompatible result is rejected.

The current structured page workflow deliberately defaults to
`qwen3.7-flash`. Qwen-OCR models such as `qwen-vl-ocr-latest` are excellent
candidates for formula, table, and document transcription, but they are not
yet enabled for this strict visual-artifact contract. Add a separate OCR
transcription stage rather than silently treating prompt-only OCR output as a
validated structured artifact.

## Root `.env`

Use the untracked project-root `.env`:

    CUMCM_LLM_PROVIDER=qwen
    CUMCM_LLM_MODEL=qwen3.7-flash
    CUMCM_LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
    CUMCM_LLM_API_KEY_ENV=DASHSCOPE_API_KEY
    CUMCM_LLM_TIMEOUT_SECONDS=120
    CUMCM_LLM_MAX_ATTEMPTS=2
    CUMCM_LLM_DEFAULT_MAX_OUTPUT_TOKENS=8192

    DASHSCOPE_API_KEY=<local-secret>

Do not place the key in `.env.example`, source files, logs, screenshots, pull
request descriptions, or committed artifacts.

## Public synthetic probe

Dry run:

    .\scripts\smoke_test_qwen.ps1

One real request using a generated 64x64 image that contains a centered black
square on a white background:

    .\scripts\smoke_test_qwen.ps1 -Execute

The probe does not read or upload the private PDF corpus.

## Private-page workflow

Dry run one failed queue item:

    .\scripts\enhance_visual_review_pages.ps1 `
      -Provider qwen `
      -PrivateRoot "data/private" `
      -QueueItemId "visual_document_demo_page_0016" `
      -MaxPages 1 `
      -RetryFailed

Only after the public synthetic probe succeeds:

    .\scripts\enhance_visual_review_pages.ps1 `
      -Provider qwen `
      -PrivateRoot "data/private" `
      -QueueItemId "visual_document_demo_page_0016" `
      -MaxPages 1 `
      -RetryFailed `
      -Execute

The original PDF page remains authoritative. Qwen output is stored only as
private derived evidence and is never allowed to overwrite extraction or
segmentation artifacts.
## Online acceptance result

The validated online profile is the pair:

    model: qwen3.7-flash
    maximum output tokens: 8192

A generated black-square image completed successfully. One real private
`invalid_unicode` PDF page also completed successfully as a normalized
`needs_review` artifact with `failed_count=0`. The artifact retained source
hashes, rendered-page hash, provider request ID, usage, latency, warnings, and
the explicit human-review requirement.

The earlier `qwen3-vl-flash` plus 2048-token attempt returned malformed JSON.
Because both the model and limit changed in the successful retry, the project
does not claim that either change alone caused the improvement. It adopts the
verified pair as the safe default.
