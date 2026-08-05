# 感知晋升结果的论文分段 / Promotion-Aware Paper Segmentation

<!-- lang: zh-CN -->
## 中文

### 替换对象与页面来源规则

重新分段时不是覆盖原提取，而是为每页解析一个当前来源：没有有效晋升时用普通提取；存在且验证通过的晋升时用批准的 `promoted_markdown`。过期、哈希不符或来源不一致的晋升不能使用。

### 输入清单

每次分段生成输入清单，记录每页选择的来源、提取/晋升哈希、批准事件和整体清单 ID。分段产物绑定该清单，后续来源变化可检测为 stale。

### 预览与重建

PowerShell 可预览受影响文档，再对单文档显式 `-Overwrite` 重建。旧分段不会因为晋升文件出现而自动变化。

### 范围与验收

该阶段只解决页面文本来源选择，不重新裁决视觉结果、不生成 PaperCard。验收检查未晋升页保持原提取、有效晋升页被采用、stale 晋升被拒绝、清单稳定且重复运行可复现。

### 命令与配置示例

以下代码块保持机器可执行形式，不翻译标识符：

```text
page 1: ordinary extraction
page 2: ordinary extraction
page 3: current approved promoted_markdown
page 4: ordinary extraction
...
→ one new segmentation result
```

```text
current valid promotion exists
→ use promoted_markdown

promotion is missing
→ use ordinary extracted text

promotion exists but is stale, corrupted, or mismatched
→ ignore it, use ordinary extracted text, and record a warning
```

```text
data/private/segmentation_inputs/pdf/<document_id>.json
```

```text
data/private/segmented_text/pdf/<document_id>.json
```

```powershell
.\scripts\segment_pdf_corpus.ps1 `
  -DocumentId "document_demo_001" `
  -UseApprovedVisualPromotions `
  -DryRun
```

```powershell
.\scripts\segment_pdf_corpus.ps1 `
  -DocumentId "document_demo_001" `
  -UseApprovedVisualPromotions `
  -Overwrite
```

```powershell
.\scripts\segment_pdf_corpus.ps1 `
  -DocumentId "document_demo_001" `
  -UseApprovedVisualPromotions
```

```text
Ruff format: passed
Ruff lint: passed
mypy: passed for 100 source files
pytest: 308 passed
git diff --check: passed
```

---

<!-- lang: en -->
## English

PR20 lets the existing deterministic segmenter consume current, human-approved
visual page text without combining old and new chunks.

## What is being replaced

Extraction problems happen before segmentation. The earlier segmentation
artifacts were produced from ordinary PDF extraction, so a page containing
replacement characters or missing formulas could already be present inside old
chunks.

PR20 does not append corrected chunks beside those old chunks. Instead, it
resolves one text source for every page and then rebuilds the affected document
from that resolved page sequence.

```text
page 1: ordinary extraction
page 2: ordinary extraction
page 3: current approved promoted_markdown
page 4: ordinary extraction
...
→ one new segmentation result
```

The old segmentation artifact is replaced only when `-Overwrite` is explicit.
This avoids keeping a broken and a corrected version active at the same time.

## Page-source rule

When promotion-aware mode is enabled:

```text
current valid promotion exists
→ use promoted_markdown

promotion is missing
→ use ordinary extracted text

promotion exists but is stale, corrupted, or mismatched
→ ignore it, use ordinary extracted text, and record a warning
```

A promotion is accepted only when its document, page, source PDF, extraction
artifact, original page text, promoted-text hash, and current approval still
match.

## Segmentation input manifest

Each promotion-aware run writes a sidecar manifest under:

```text
data/private/segmentation_inputs/pdf/<document_id>.json
```

The manifest records:

- the original extraction artifact SHA-256;
- the resolved segmentation-input SHA-256;
- one source decision for every page;
- promotion, review-event, and visual-artifact identifiers for promoted pages;
- ignored stale or invalid promotion warnings;
- a deterministic manifest identity.

The normal segmentation artifact remains under:

```text
data/private/segmented_text/pdf/<document_id>.json
```

The source files under `extracted_text`, `visual_enhancements`,
`visual_reviews`, and `promoted_pages` are never modified.

## Preview affected documents

Dry-run performs all source validation and segmentation in memory but writes
nothing:

```powershell
.\scripts\segment_pdf_corpus.ps1 `
  -DocumentId "document_demo_001" `
  -UseApprovedVisualPromotions `
  -DryRun
```

The output reports the number of promoted pages and ignored promotions.

## Rebuild one affected document

The first replacement of an existing segmentation artifact must be explicit:

```powershell
.\scripts\segment_pdf_corpus.ps1 `
  -DocumentId "document_demo_001" `
  -UseApprovedVisualPromotions `
  -Overwrite
```

Run the same command again without `-Overwrite` to verify stable reuse:

```powershell
.\scripts\segment_pdf_corpus.ps1 `
  -DocumentId "document_demo_001" `
  -UseApprovedVisualPromotions
```

An unchanged page-source manifest, resolved input hash, and segmentation policy
produce `REUSED` rather than a duplicate artifact.

## Scope boundary

PR20 rebuilds page-aware sections and chunks only. It does not yet regenerate
knowledge cards, card relations, embeddings, or a retrieval index. Those
artifacts must be rebuilt from the new chunks in the next downstream stage.

<!-- BEGIN PR20 ACCEPTANCE -->
## Acceptance evidence

Repository quality checks completed successfully:

```text
Ruff format: passed
Ruff lint: passed
mypy: passed for 100 source files
pytest: 308 passed
git diff --check: passed
```

Private-corpus acceptance was performed on two affected documents without
publishing their identifiers or content:

- dry-run selected two documents and planned two rebuilds;
- exactly two current approved visual promotions were used;
- no promotion was ignored and no document failed;
- the first execution rebuilt both segmentation artifacts;
- the second unchanged execution reused both artifacts;
- each resolved-input manifest identified the intended promoted page;
- each segmentation artifact was hash-linked to its resolved mixed-source input;
- original extraction, visual evidence, review, and promotion artifacts remained
  separate from the rebuilt segmentation output.

This confirms that the workflow replaces affected page text before
segmentation. It does not append corrected chunks to stale chunks.
<!-- END PR20 ACCEPTANCE -->
