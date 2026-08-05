# 已批准视觉页面晋升 / Approved Visual-Page Promotion

<!-- lang: zh-CN -->
## 中文

### 目的与资格

本阶段把当前、人工批准且指纹匹配的视觉候选转换成下游可消费的私有页面文本。只有队列缓存和有效决定均为 approved、决定哈希匹配当前视觉字节、视觉身份仍匹配 PDF/提取、提取哈希仍匹配时才可晋升。

### 输出与执行

晋升产物保存在 `promoted_pages/pdf/<document_id>/page_<NNNN>.json`，同时保留原提取文本、晋升 Markdown、各层哈希、批准事件与模型来源。默认 dry run 只验证和列出；`-Execute` 才写入。相同输入重复执行复用；新批准来源不同则原子替换 current 文件，历史仍由账本保存。

### 安全边界与分段关系

文件存在不等于可信，下游必须重新验证视觉哈希和批准事件。PR19 不重写旧分段；无有效晋升的页继续使用普通提取，有有效晋升的页在显式重新分段时优先 `promoted_markdown`。这种分离使“允许哪个文本下游使用”和“何时重建文档”可独立审查。

### 命令与配置示例

以下代码块保持机器可执行形式，不翻译标识符：

```text
promoted_pages/pdf/<document_id>/page_<NNNN>.json
```

```powershell
.\scripts\promote_approved_visual_pages.ps1
```

```powershell
.\scripts\promote_approved_visual_pages.ps1 `
  -QueueItemId "visual_document_demo_001_page_0001" `
  -MaxPages 1
```

```powershell
.\scripts\promote_approved_visual_pages.ps1 -Execute
```

```text
page without a current valid promotion
→ use ordinary extracted page text

page with a current valid promotion
→ prefer promoted_markdown
```

---

<!-- lang: en -->
## English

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
