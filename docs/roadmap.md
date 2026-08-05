# 路线图 / Roadmap

<!-- lang: zh-CN -->


### 已完成

PR1–PR5 建立项目基础和 PaperCard；PR6–PR13 建立源注册、PDF 摄取、审计、分段、清单和视觉队列；PR14–PR17 建立提供商抽象、视觉提供商、能力路由和第三方 Codex；PR18–PR22 建立人工裁决、晋升、重新分段、草稿、复核和发布；PR23 完成确定性词法检索和元数据过滤；PR24 完成证据约束 Agentic RAG 查询和全仓库中文优先双语迁移。

### 当前：PR25 — 检索与 Agent 回归评估

PR25 增加固定版本的公开合成语料和查询集，在临时目录中构建 PR23 词法索引，并通过确定性 FakeProvider 运行 PR24 Agent。指标包括 Recall@K、Hit@K、MRR、过滤精确匹配、禁止命中、Agent 状态与执行契约、引用策略、引用可导航性、不支持声明率、`insufficient_evidence` 正确率和提示注入探针。

默认命令在阈值失败时返回非零，不读取私有语料、不读取密钥、不调用网络或真实模型。开放域语义忠实度、公式/表格恢复和真实提供商可靠性仍需后续公开标注集或显式本地验收。

### 当前验证

PR24 基线为 374 项本地测试和通过的 GitHub Python Quality Gate。PR25 的 11 项评估定向测试和默认离线基准已在交付环境通过，评估集 SHA-256 为 `0a15e9c8600db3bfef8be681a4e62b669fe4a38161133440a8e299842546606d`；完整仓库质量门和 GitHub CI 尚待用户检出执行。

### 计划

PR26 增加 FastAPI/CLI 查询面、Web UI、PDF 引用导航、状态报告、安装与发布打包。后续评估扩展将增加更大的公开标注集、公式/表格恢复检查以及显式在线提供商可靠性、延迟和成本报告。

### 延后事项

批量视觉增强的恢复/限速/预算控制、经过评估后再引入的向量嵌入与混合检索、积累足够人工标签后的风险型自动批准、自动批准随机抽检，以及 Codex SDK 传输仍在 backlog。

旧计划中的 PR 编号不能重复使用；真实合并提交始终具有最高权威。

### 命令与配置示例

以下代码块保持机器可执行形式，不翻译标识符：

```text
versioned synthetic corpus and query set
→ temporary PR23 lexical index
→ retrieval and PR24 Agent cases
→ deterministic metrics
→ versioned thresholds
→ JSON report or failing exit code
```

```powershell
.\scripts\evaluate_retrieval_agent.ps1
```

---

<!-- lang: en -->


This file records the real implementation sequence. Old plans remain visible as
superseded history instead of silently reusing their PR numbers.

## Completed

- PR1–PR5: project foundation and PaperCard domain/repository.
- PR6–PR13: source registry, PDF ingestion, audit, segmentation, manifests, and
  visual-review queue.
- PR14–PR17: provider abstraction, visual providers, capability routing, and
  third-party Codex CLI bridge.
- PR18: visual human adjudication.
- PR19: approved visual-page promotion.
- PR20: promotion-aware re-segmentation.
- PR21: private segmentation-aware PaperCard drafts.
- PR22: fingerprint-bound PaperCard review, explicit publication, and historical
  documentation repair.
- PR23: deterministic lexical retrieval, strict metadata filters, private index
  lifecycle management, field explanations, and evidence back-links.
- PR24: evidence-grounded Agentic RAG, local citation verification, safe refusal,
  dry-run-first execution, and complete Chinese-first bilingual documentation.

See `project-history.md` for individual commits and documentation links.

## Current

### PR25 — retrieval and Agent regression evaluation

```text
versioned synthetic corpus and query set
→ temporary PR23 lexical index
→ retrieval and PR24 Agent cases
→ deterministic metrics
→ versioned thresholds
→ JSON report or failing exit code
```

- Recall@K, Hit@K, and MRR;
- exact filter-result and forbidden-card checks;
- Agent disposition and execution-contract accuracy;
- citation-policy and final-citation navigability;
- fixed-label unsupported-claim rate;
- `insufficient_evidence` and prompt-injection probes;
- offline FakeProvider execution with no private corpus, key, network, or real
  provider access.

### Current validation

The confirmed PR24 baseline is 374 local tests and a passing GitHub Python
Quality Gate. In the delivery environment, 11 evaluation-focused tests and the
default offline benchmark passed; the evaluation-set SHA-256 was
`0a15e9c8600db3bfef8be681a4e62b669fe4a38161133440a8e299842546606d`.
The complete repository quality gate and GitHub CI remain pending in the user's
checkout.

## Planned

### PR26 — API, UI, packaging, and release

- FastAPI/CLI query surface;
- local review and document UI;
- citation-to-PDF navigation;
- provider status and run reports;
- Docker/install documentation;
- public demo without private corpus data.

## Deferred backlog

- resumable, rate-limited, budget-bounded batch visual enhancement;
- optional vector embeddings after lexical evaluation exists;
- risk-based automatic approval after sufficient labeled review history;
- random sampling of automatically approved results;
- experimental Codex SDK transport after parity with verified `codex exec`.

## Superseded numbering

The early conversation plan assigned PR19 to batch visual enhancement, PR20 to a
canonical evidence layer, and PR22 to retrieval. Actual merged PR19–PR21 instead
implemented approved-page promotion, promotion-aware segmentation, and private
PaperCard drafts. Those merged commits are authoritative. Unimplemented ideas
were moved to the backlog or renumbered; old numbers must not be reused.
