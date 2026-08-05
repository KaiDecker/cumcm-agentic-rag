# 视觉增强人工裁决 / Visual-Enhancement Human Adjudication

<!-- lang: zh-CN -->
## 中文

### 命令与私有账本

人工裁决命令支持 list、show、approve、reject、request-correction 和 add-note。事件追加写入私有 JSONL/CSV 账本，记录审阅者、时间、动作、备注和精确视觉产物指纹。

### 指纹与 stale 决策

批准只对精确字节有效。视觉产物、源 PDF 或提取身份变化后，旧决定成为 stale，不能被下游晋升使用。队列状态是可重建缓存，追加式账本是审计来源。

### 比较、隐私与非目标

审阅者要把公式、表格、代码和关键文本与原始页面比较。私人页面内容、哈希和备注不进入公开仓库。该阶段不自动批准、不发布 PaperCard、不替换原始提取。

### 纠错循环、共享语言与超时

request-correction 产生新候选，仍需新的指纹绑定决定。提示和结果可按项目语言策略使用中文，但机器字段保持英文。第三方 Codex 可显式调整超时，不得静默切换提供商。

### 命令与配置示例

以下代码块保持机器可执行形式，不翻译标识符：

```powershell
.\scripts\review_visual_enhancements.ps1 <command> [arguments]
```

```text
list
show
approve
reject
request-correction
add-note
```

```powershell
.\scripts\review_visual_enhancements.ps1 list
```

```powershell
.\scripts\review_visual_enhancements.ps1 list --all
```

```powershell
.\scripts\review_visual_enhancements.ps1 list `
  --status needs_review `
  --provider qwen `
  --limit 20
```

```powershell
.\scripts\review_visual_enhancements.ps1 show `
  visual_document_demo_001_page_0016
```

```powershell
.\scripts\review_visual_enhancements.ps1 approve `
  visual_document_demo_001_page_0016 `
  --reviewer "local-reviewer" `
  --note "Compared with the original PDF page."
```

```powershell
.\scripts\review_visual_enhancements.ps1 reject `
  visual_document_demo_001_page_0016 `
  --reviewer "local-reviewer" `
  --note "The formula transcription is not reliable."
```

```powershell
.\scripts\review_visual_enhancements.ps1 request-correction `
  visual_document_demo_001_page_0016 `
  --reviewer "local-reviewer" `
  --note "Recheck the small subscript and interval bound."
```

```powershell
.\scripts\review_visual_enhancements.ps1 add-note `
  visual_document_demo_001_page_0016 `
  --reviewer "local-reviewer" `
  --note "The printed page number differs from the logical PDF page."
```

```text
data/private/visual_reviews/pdf/review_ledger.jsonl
data/private/visual_reviews/pdf/review_ledger.csv
```

```text
data/private/visual_enhancements/pdf/<document_id>/page_<NNNN>.json
```

```text
approve             -> approved
reject              -> rejected
request-correction  -> correction_requested
add-note            -> unchanged
```

```powershell
.\scripts\enhance_visual_review_pages.ps1 `
  -Provider third_party_codex `
  -PrivateRoot "data/private" `
  -QueueItemId "<queue-item-id>" `
  -MaxPages 1 `
  -RetryCorrectionRequested
```

```powershell
.\scripts\enhance_visual_review_pages.ps1 `
  -Provider third_party_codex `
  -QueueItemId "<queue-item-id>" `
  -MaxPages 1 `
  -RetryFailed `
  -TimeoutSeconds 300
```

---

<!-- lang: en -->
## English

PR #18 adds a private, auditable human-review layer for model-derived PDF page
evidence.

The workflow does not call a model and never modifies the original PDF,
extraction artifact, rendered page, or visual-enhancement artifact.

## Commands

The PowerShell entry point is:

```powershell
.\scripts\review_visual_enhancements.ps1 <command> [arguments]
```

Supported commands:

```text
list
show
approve
reject
request-correction
add-note
```

List reviewable and stale artifacts:

```powershell
.\scripts\review_visual_enhancements.ps1 list
```

Include all queue items that already have visual artifacts:

```powershell
.\scripts\review_visual_enhancements.ps1 list --all
```

Filter by queue or effective review status:

```powershell
.\scripts\review_visual_enhancements.ps1 list `
  --status needs_review `
  --provider qwen `
  --limit 20
```

Show the source locations, bounded extraction excerpt, structured visual result,
and review history for one queue item:

```powershell
.\scripts\review_visual_enhancements.ps1 show `
  visual_document_demo_001_page_0016
```

Machine-readable output is available with `--json`.

Approve an artifact:

```powershell
.\scripts\review_visual_enhancements.ps1 approve `
  visual_document_demo_001_page_0016 `
  --reviewer "local-reviewer" `
  --note "Compared with the original PDF page."
```

Reject an artifact:

```powershell
.\scripts\review_visual_enhancements.ps1 reject `
  visual_document_demo_001_page_0016 `
  --reviewer "local-reviewer" `
  --note "The formula transcription is not reliable."
```

Request another visual pass:

```powershell
.\scripts\review_visual_enhancements.ps1 request-correction `
  visual_document_demo_001_page_0016 `
  --reviewer "local-reviewer" `
  --note "Recheck the small subscript and interval bound."
```

Add a note without changing the effective decision:

```powershell
.\scripts\review_visual_enhancements.ps1 add-note `
  visual_document_demo_001_page_0016 `
  --reviewer "local-reviewer" `
  --note "The printed page number differs from the logical PDF page."
```

## Private ledger

Review history is stored beneath the ignored private root:

```text
data/private/visual_reviews/pdf/review_ledger.jsonl
data/private/visual_reviews/pdf/review_ledger.csv
```

Each event records:

- deterministic event ID;
- queue item, document, and page identity;
- action;
- reviewer;
- timezone-aware review time;
- notes;
- private visual-artifact path;
- SHA-256 of the exact visual-artifact file bytes.

The JSONL file is authoritative. The CSV file is a spreadsheet-friendly view.
Both are rewritten atomically while preserving append order.

## Artifact binding and stale decisions

A human decision applies only when its recorded artifact SHA-256 equals the
current SHA-256 of:

```text
data/private/visual_enhancements/pdf/<document_id>/page_<NNNN>.json
```

If artifact bytes change:

- prior events remain in the ledger;
- prior decisive events are reported as stale;
- stale approval does not count as current approval;
- a new decision must be recorded for the new hash.

Restoring exactly the same artifact bytes restores the same hash binding. The
ledger does not silently mutate or delete history.

## Queue-state cache

The ledger is the review system of record. The visual-review queue keeps a
derived workflow status for deterministic filtering:

```text
approve             -> approved
reject              -> rejected
request-correction  -> correction_requested
add-note            -> unchanged
```

Identical repeated commands are idempotent. They reuse the existing event ID
and can repair a queue-state cache that was not updated after an interrupted
write.

The paid visual-enhancement selector continues to accept only `pending` items
and explicit retries of `failed` items. Approved, rejected,
correction-requested, and needs-review items are not silently resubmitted.

## Comparison boundary

`show` reports:

- original PDF private path and page number;
- extraction artifact path and a bounded page-text excerpt;
- rendered image private path;
- structured transcription;
- LaTeX, table, and code blocks;
- summary, confidence, warnings, and provider provenance;
- current artifact hash;
- effective decision and full event history.

The original PDF remains authoritative. The command does not automatically
open a PDF viewer or image viewer.

## Privacy

The review ledger may contain private paths, reviewer identities, and notes. It
must not be committed.

The ledger does not store:

- source PDF bytes;
- rendered image bytes;
- API keys;
- gateway configuration;
- prompts;
- complete model request payloads.

Public documentation and pull-request descriptions should contain only
anonymous aggregate acceptance results.

## Non-goals

PR #18 does not add:

- batch model execution;
- concurrency or budget controls;
- provider fallback;
- canonical evidence;
- PaperCard generation;
- retrieval indexes;
- embeddings;
- agent workflows;
- an API or Web UI;
- Codex SDK transport.

## Correction loop and shared language policy

A `correction_requested` item remains excluded from normal model selection.
Reprocessing requires an explicit one-page retry flag. First run a dry plan:

```powershell
.\scripts\enhance_visual_review_pages.ps1 `
  -Provider third_party_codex `
  -PrivateRoot "data/private" `
  -QueueItemId "<queue-item-id>" `
  -MaxPages 1 `
  -RetryCorrectionRequested
```

Only after checking the selected item, add `-Execute` to make the request.

Visual prompt version `visual-page-v2` applies the same language policy to
OpenAI, Qwen, and third-party Codex:

- source-language prose must be transcribed in its original language;
- visible Chinese prose must not be replaced by an English page summary;
- `visual_summary` and `warnings` must use Simplified Chinese;
- formulas remain LaTeX;
- source typos and questionable notation remain unchanged and are explained in
  Chinese warnings rather than silently corrected.

A deterministic post-check adds a Chinese review warning and forces
`review_required=true` when Chinese source text loses its Chinese transcription,
when the summary has no Chinese characters, or when provider warnings contain
no Chinese characters. This check does not translate or invent content.

Because the prompt version and artifact bytes change, earlier human decisions
remain in history but become stale for the new artifact automatically.
## Third-party Codex timeout override

The visual enhancement command accepts `-TimeoutSeconds` for unusually slow
pages. The value applies to both explicit `-Provider` routing and `-Profile`
routing. The provider default remains unchanged when the option is omitted.

Use a dry run first:

```powershell
.\scripts\enhance_visual_review_pages.ps1 `
  -Provider third_party_codex `
  -QueueItemId "<queue-item-id>" `
  -MaxPages 1 `
  -RetryFailed `
  -TimeoutSeconds 300
```

Add `-Execute` only after confirming the selected page. The maximum accepted
value is 600 seconds. The timeout applies to one local Codex CLI request; a
remote service may still finish after the local timeout, but the project cannot
use that result unless the CLI returns it before the deadline.
