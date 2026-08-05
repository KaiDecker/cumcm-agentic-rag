# 感知分段证据的 PaperCard 草稿 / Segmentation-Aware PaperCard Drafts

<!-- lang: zh-CN -->
## 中文

### 目的与输入

本阶段从当前有效的分段产物和输入清单生成私有 PaperCard 草稿。它选择有代表性的 chunk，构造有界提示，并要求结构化模型输出。草稿绑定分段文件、源提取、输入清单、所选 chunk 和生成输入哈希。

### 证据选择与私有产物

选择覆盖摘要、问题分析、模型、求解、验证和结论等部分，同时限制字符数和输出 token。草稿保存在 `data/private/card_drafts/papers`，状态固定为 `draft`，不会进入检索。

### Dry run、执行与复用

默认只展示计划和路由，不调用模型；`-Execute` 才发送选定文本。相同输入和模型配置可复用，变化时需要显式 overwrite/新草稿。提供商来源、模型、请求 ID、用量、警告和遗漏 chunk 数都写入私有产物。

### 安全与验证

模型不能创造证据锚点；方法必须引用已包含 chunk。自动测试使用 FakeProvider。第三方 Codex 请求应保持结构化 JSON 兼容。使用晋升页面的草稿必须能追溯到清单中的批准来源。

### 私有验收

真实验收逐文档进行，只记录匿名汇总；标题、ID、哈希、模型正文和具体备注留在私有目录。

### 命令与配置示例

以下代码块保持机器可执行形式，不翻译标识符：

```text
current promotion-aware segmentation
→ deterministic evidence selection
→ structured text-model generation
→ private PaperCard draft
→ later human review and publication
```

```text
data/private/card_drafts/papers/<document_id>.json
```

```powershell
.\scripts\generate_paper_card_drafts.ps1 `
  -DocumentId @("document_demo_alpha") `
  -Profile deepseek_qwen
```

```powershell
.\scripts\generate_paper_card_drafts.ps1 `
  -DocumentId @("document_demo_alpha") `
  -Profile deepseek_qwen `
  -Execute
```

```powershell
.\scripts\generate_paper_card_drafts.ps1 `
  -DocumentId @("document_demo_alpha") `
  -Profile deepseek_qwen `
  -Overwrite `
  -Execute
```

```text
data/private/card_drafts/papers/history/<document_id>/<draft_id>.json
```

```text
Ruff format: passed
Ruff lint: passed
mypy: passed
pytest: 329 passed
git diff --check: passed
```

```text
included in generation input
≠ selected as final method evidence
```

```text
Ruff format: passed
Ruff lint: passed
mypy: passed for 105 source files
pytest: 329 passed
git diff --check: passed
```

---

<!-- lang: en -->
## English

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
