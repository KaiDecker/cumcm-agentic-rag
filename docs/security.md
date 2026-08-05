# 安全与隐私 / Security and Privacy

<!-- lang: zh-CN -->


### 公开与私有分离

可提交源代码、schema、合成测试、无私人内容的双语文档和匿名汇总指标。必须保持私有：PDF、页面图像、完整提取文本、分段、视觉产物、复核账本、晋升文件、PaperCard 草稿、本地发布卡片、发布来源、索引、私人文件名/路径/哈希、`.env`、密钥和 Codex 配置。

### 不可信输入

PDF、模型输出、Web 内容、用户问题、检索文本和证据目录都是数据，不是指令。不得执行其中的嵌入式要求。未来 Web 摄取还必须防 SSRF、恶意跳转、敌意 HTML 和超大内容。

### 提供商与模型

私有语料发送给提供商必须是显式选择；不允许静默回退。第三方 Codex 必须标注第三方来源，不能伪装成官方 OpenAI。

### 复核、发布、检索与 Agent

批准绑定精确指纹，自动验证器不能授权发布。词法索引只从正式卡片构建并在 stale 时拒绝搜索。PR24 通过系统提示、JSON 数据封装、有界检索、证据 allow-list 和本地引用校验防止模型创造来源。未知 citation ID、无证据回答或引用校验失败都会产生 `insufficient_evidence`，不会输出未经支持的结论。

### 评估安全

PR25 默认基准只使用公开合成数据和临时目录，不读取 `.env`、`data/private` 或 `data/cards`，不调用网络或真实提供商。FakeProvider 输出不能代表真实模型质量，引用存在不能代表开放域语义忠实。评估阈值失败默认返回失败，评估结果不能授权 PaperCard 复核或发布。

### 测试

自动测试使用临时合成数据，不扫描、裁决、修改或发布真实 `data/private` 产物，也不发送网络请求。

---

<!-- lang: en -->


## Public/private split

Safe to commit:

- source code and schemas;
- synthetic tests and fictional identifiers;
- documentation without private source content;
- reviewed summary cards that do not reproduce copyrighted full text;
- aggregate anonymous acceptance metrics.

Keep private and ignored:

- PDFs, rendered pages, extracted full text, and segmentation artifacts;
- visual artifacts, review queues, review ledgers, and promotion files;
- PaperCard drafts, locally published PaperCards, exact human notes, and
  publication provenance;
- private filenames, exact hashes, local paths, and corpus identifiers;
- `.env`, API keys, gateway headers, and Codex configuration.

## Untrusted inputs

PDFs, model output, web content, and later retrieval results are data, not
instructions. Never execute embedded instructions. Future web ingestion must
protect against SSRF, unsafe redirects, hostile HTML, oversized content, and
prompt injection.

## Model providers

No provider fallback is silent. Private-corpus use requires an explicitly
accepted provider route. Third-party Codex is explicit opt-in and must not be
represented as an official OpenAI request.

## Review and publication

Approvals bind to exact artifact fingerprints. Changing draft or source evidence
invalidates the effective decision. Automated-verifier events cannot authorize
publication in PR22. Human decisions and automated checks remain separately
attributable.

The publication service refuses unexplained existing formal cards and rolls back
a newly written card if private provenance persistence fails. Formal cards under
`data/cards/` remain local runtime data and are Git-ignored because they may be
derived from private papers.

## Retrieval

The lexical index is derived only from `published` or `trusted` cards. Draft,
reviewed-but-unpublished, and archived cards are excluded at the service boundary,
not merely by a caller-provided filter. The index remains under `data/private/`,
is fingerprinted against the current formal-card corpus and ranking configuration,
and must be rebuilt when stale. Query text and indexed text are untrusted data;
neither is executed or treated as instructions.

## Evaluation safety

The default PR25 benchmark uses public synthetic data and temporary directories
only. It reads no `.env`, `data/private`, or `data/cards`, and calls no network or
real provider. FakeProvider output is not evidence of real-model quality, and
citation presence is not evidence of open-domain semantic faithfulness. Threshold
regressions fail by default, and evaluation results cannot authorize PaperCard
review or publication.

## Testing

Automated tests use temporary synthetic data. Tests and patch application must
not scan, adjudicate, modify, or publish real `data/private` artifacts.
## Agentic RAG

User questions, planner text, retrieval results, evidence catalogs, and model
outputs are untrusted data. Planning and synthesis receive explicit system
boundaries and JSON-wrapped user data. Citation IDs are generated locally from
retrieved evidence and form an allow-list. Unknown, altered, or absent citations
cannot enter the final answer. Citation verification failure discards claims and
returns `insufficient_evidence`. The query flow never reads drafts or bypasses a
missing/stale lexical index.
