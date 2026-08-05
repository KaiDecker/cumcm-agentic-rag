# PDF 视觉复核队列 / PDF Visual-Review Queue

<!-- lang: zh-CN -->
## 中文

### 输入与输出

视觉复核队列读取语料审计与逐页提取产物，为替换字符、图像页、空文本、低文本量或其他可疑页面创建确定性队列项。队列和报告保持在 `data/private/`。

### 状态生命周期与合并

状态区分 pending、completed、needs_review、failed、approved 等。重复生成要按稳定 ID 合并，不丢失已有人工/模型状态；源哈希变化会使旧候选失效或重新排队。

### Windows 使用

PowerShell 支持生成、限制文档/页数、查看状态和选择候选。默认行为不能发送模型请求；后续视觉增强需要显式执行。

### 安全边界与纠错重试

队列项只是候选，不是已验证文本。原始 PDF 页面仍是权威。显式纠错重试必须保留旧产物和来源，并且不能绕过人工裁决。

### 命令与配置示例

以下代码块保持机器可执行形式，不翻译标识符：

```text
data/private/visual_review/pdf/queue.jsonl
data/private/visual_review/pdf/queue.csv
```

```text
pending
skipped
completed
failed
needs_review
resolved
```

```text
approved
rejected
correction_requested
```

```powershell
.\scripts\generate_visual_review_queue.ps1 `
  -PrivateRoot "data/private"
```

```powershell
.\scripts\generate_visual_review_queue.ps1 `
  -PrivateRoot "data/private" `
  -DocumentId "document_2024_b999"
```

```powershell
.\scripts\generate_visual_review_queue.ps1 `
  -PrivateRoot "data/private" `
  -ExcludeEmptyPages
```

```powershell
.\scripts\review_visual_enhancements.ps1 list
```

---

<!-- lang: en -->
## English

The visual-review queue records PDF pages that may benefit from OCR or
multimodal processing. Queue generation is deterministic and does not call an
external model.

## Inputs

The generator reads registered uploaded-PDF records and page-aware extraction
artifacts beneath `data/private/`.

A page enters the queue when it is classified as:

- `sparse_text`;
- `image_only`;
- `empty`;
- `error`;
- or its extraction warnings report invalid Unicode surrogate replacement.

Empty pages are retained for auditability but automatically marked `skipped`,
so a paid model workflow does not submit them.

## Outputs

The canonical private queue and spreadsheet-friendly view are:

```text
data/private/visual_review/pdf/queue.jsonl
data/private/visual_review/pdf/queue.csv
```

Each item contains document and page identity, source and extraction SHA-256
hashes, issue types, diagnostics, lifecycle status, and optional automatic
resolution metadata.

These files contain private source paths and must not be committed.

## Status lifecycle

Detection and enhancement statuses are:

```text
pending
skipped
completed
failed
needs_review
resolved
```

PR #18 adds human-adjudication cache statuses:

```text
approved
rejected
correction_requested
```

The separate review ledger remains the source of truth for human decisions.
Queue status exists to make selection and operational state deterministic.

## Merge behavior

Queue identity is `document_id + page_number`.

Repeated generation:

- adds newly detected pages as `pending`;
- preserves existing model or human status when source and extraction evidence
  are unchanged;
- resets changed detections to `pending`;
- marks disappeared detections as `resolved`;
- leaves unselected documents unchanged during a selective run.

A changed visual-enhancement artifact does not delete review history. Its prior
decision becomes stale because the ledger is bound to the exact artifact
SHA-256.

## Windows usage

Scan all extraction artifacts:

```powershell
.\scripts\generate_visual_review_queue.ps1 `
  -PrivateRoot "data/private"
```

Scan selected documents:

```powershell
.\scripts\generate_visual_review_queue.ps1 `
  -PrivateRoot "data/private" `
  -DocumentId "document_2024_b999"
```

Exclude empty pages:

```powershell
.\scripts\generate_visual_review_queue.ps1 `
  -PrivateRoot "data/private" `
  -ExcludeEmptyPages
```

Review existing visual artifacts:

```powershell
.\scripts\review_visual_enhancements.ps1 list
```

See `docs/visual-review-adjudication.md` for the complete human-review workflow.

## Safety boundary

Queue generation does not render pages, run OCR, call an LLM, or modify source
and extraction artifacts.

Visual enhancement is stored separately under
`data/private/visual_enhancements/`. Human review is stored separately under
`data/private/visual_reviews/`. Neither may silently overwrite the original
PDF or extraction evidence.

## Explicit correction retry

`correction_requested` remains ineligible by default. A new model request is
possible only when the operator supplies `-RetryCorrectionRequested`, normally
with one exact queue item and `-MaxPages 1`. Prompt version changes prevent an
old artifact from being silently reused.
