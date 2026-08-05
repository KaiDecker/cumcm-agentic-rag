# 架构 / Architecture

<!-- lang: zh-CN -->


### 产品目标

系统面向可审计的数学建模研究与决策支持，不是自动竞赛答案生成器。来源、历史可用性、不确定性、人工复核和安全失败是一级约束。

### 证据流水线与数据层

流水线从原始 PDF 经注册、逐页提取、审计、确定性分段、视觉候选、人工裁决、已批准文本晋升、重新分段、PaperCard 草稿、复核发布、词法检索，进入 PR24 Agentic RAG 应用层；PR25 在生产路径之外增加只读、离线、可重建的评估层。

数据层分为：源层、派生证据层、已复核证据层、知识层、检索层、应用层和评估层。可重建缓存不是权威；原始页面、追加式账本和精确指纹绑定才是审计依据。

### LLM 与 Agent 边界

文本和视觉提供商独立路由，不静默回退。PR24 的 Agent 使用两个结构化模型阶段：规划和合成。检索由本地确定性服务执行，模型不能直接访问草稿或任意文件。证据目录为引用白名单；模型只返回 citation ID，本地校验器决定是否允许回答性内容进入最终报告。

### 评估层

PR25 评估层使用版本化公开合成卡片和查询集，在临时目录中创建仓库与索引，通过确定性 FakeProvider 运行真实 PR24 服务，并输出指标、输入 SHA-256 与阈值结果。它不读取生产私有语料、不修改正式卡片或索引，也不能授权复核或发布。引用策略指标与开放域语义忠实度必须明确区分。

### 发布与检索边界

草稿只有在当前字节获得有效人类批准并通过源验证后才能发布。词法索引只包含 `published`/`trusted` 卡片，并绑定语料与配置指纹；missing/stale 状态阻止搜索。Agent 不改变这些边界，也不自动复核或发布。

### 命令与配置示例

以下代码块保持机器可执行形式，不翻译标识符：

```text
private PDF
→ document registry and manifest
→ page-aware extraction
→ corpus audit and deterministic segmentation
→ visual-review queue for suspicious pages
→ capability-routed visual enhancement
→ fingerprint-bound human visual adjudication
→ promotion of approved visual page text
→ promotion-aware re-segmentation
→ private PaperCard draft generation
→ fingerprint-bound PaperCard review and publication
→ deterministic lexical retrieval over formal PaperCards
→ evidence-grounded Agentic RAG with local citation verification
→ fixed offline retrieval and Agent regression evaluation
```

```text
openai            text OpenAI       vision OpenAI
deepseek_qwen     text DeepSeek     vision Qwen
qwen              text Qwen         vision Qwen
third_party_codex text Codex CLI    vision Codex CLI
```

---

<!-- lang: en -->


## Product goal

CUMCM Agentic RAG is an auditable research and decision-support system for
mathematical modeling. It is not an automatic competition-answer generator.
Provenance, historical availability, uncertainty, and review are first-class
constraints.

## Current evidence pipeline

```text
private PDF
→ document registry and manifest
→ page-aware extraction
→ corpus audit and deterministic segmentation
→ visual-review queue for suspicious pages
→ capability-routed visual enhancement
→ fingerprint-bound human visual adjudication
→ promotion of approved visual page text
→ promotion-aware re-segmentation
→ private PaperCard draft generation
→ fingerprint-bound PaperCard review and publication
→ deterministic lexical retrieval over formal PaperCards
→ evidence-grounded Agentic RAG with local citation verification
→ fixed offline retrieval and Agent regression evaluation
```

## Data layers

- **Source layer:** original PDFs and registry metadata.
- **Derived evidence layer:** extraction, segmentation, visual candidates, and
  page-source manifests.
- **Reviewed evidence layer:** visual adjudication and approved promotions.
- **Knowledge layer:** private PaperCard drafts, review ledger, published cards,
  and publication provenance.
- **Retrieval layer:** private rebuildable lexical index over published/trusted
  PaperCards, deterministic ranking, strict metadata filters, and evidence
  back-links.
- **Application layer:** structured Agentic RAG planning and synthesis plus local
  citation verification.
- **Evaluation layer:** versioned public synthetic cases, temporary runtime
  artifacts, deterministic metrics, thresholds, and machine-readable reports.

## Authority and immutability

The original PDF page remains the highest-authority source for formulas, tables,
diagrams, and code. Model output never silently overwrites source extraction.
Promotion and publication create new artifacts and preserve their inputs.

Operational status caches may be rebuilt. Append-only review ledgers and exact
fingerprint bindings are the audit sources of truth.

## LLM routing

Profiles select text and vision providers independently:

```text
openai            text OpenAI       vision OpenAI
deepseek_qwen     text DeepSeek     vision Qwen
qwen              text Qwen         vision Qwen
third_party_codex text Codex CLI    vision Codex CLI
```

There is no silent provider fallback. Third-party Codex transport delegates
provider configuration to the user's local Codex CLI settings.

## Evaluation boundary

PR25 runs versioned public synthetic cards and queries in a temporary repository.
A deterministic FakeProvider drives the real PR24 planning/synthesis contract and
local citation verifier. Evaluation is read-only relative to production data: it
does not read the private corpus, modify formal cards or indexes, call a network
provider, or authorize review/publication. Structural citation metrics are kept
separate from claims of open-domain semantic faithfulness.

## PaperCard publication boundary

A generated card remains private with `review_status=draft`. PR22 publishes only
when the current draft bytes have an effective human approval and all current
source checks pass. The published card is a new model copy with
`review_status=published`; draft and evidence artifacts remain unchanged.

## Lexical retrieval boundary

PR23 indexes only cards whose current `review_status` is `published` or `trusted`.
The index is a private, rebuildable cache under `data/private/retrieval`. It is
bound to a deterministic corpus fingerprint and retrieval configuration hash.
Search refuses missing or stale indexes rather than silently querying obsolete
knowledge. Ranking is deterministic and returns field contributions plus method
evidence back-links; no embedding provider is required.
## Agentic RAG boundary

PR24 uses two structured LLM stages: planning and synthesis. The model never
searches files directly. Local retrieval executes bounded PR23 queries and turns
method evidence back-links into an allow-listed citation catalog. The synthesizer
may return only catalog citation IDs. A local verifier rejects unknown or missing
IDs and replaces answer-bearing output with `insufficient_evidence`. The Agent
does not review or publish cards and does not bypass missing or stale indexes.
