# 路线图 / Roadmap

<!-- lang: zh-CN -->
## 中文

### 已完成

PR1–PR5 建立项目基础和 PaperCard；PR6–PR13 建立源注册、PDF 摄取、审计、分段、清单和视觉队列；PR14–PR17 建立提供商抽象、视觉提供商、能力路由和第三方 Codex；PR18–PR22 建立人工裁决、晋升、重新分段、草稿、复核和发布；PR23 完成确定性词法检索和元数据过滤。

### 当前：PR24 — Agentic RAG 查询流程与全仓库双语文档

流程为：查询分析 → 受限检索计划 → PR23 检索 → 证据目录 → 结构化回答草案 → 本地引用验证 → 已验证报告或 `insufficient_evidence`。同时完成所有 Markdown 的中文优先双语迁移和契约检查。

### 当前验证

本地质量门已通过：格式化和 Ruff 通过，mypy 检查 119 个源文件无问题，pytest 374 项通过，`git diff --check` 无错误。dry run 未发送问题；一次匿名实时验收完成 3 条有界检索、19 条可导航证据和 2 次模型调用，最终回答通过本地引用验证且错误数为 0。GitHub CI 待 PR 创建后执行。
### 计划

PR25 增加检索和 Agent 回归评估：Recall@K、MRR、引用正确性、答案忠实度、不支持声明率、公式/表格恢复检查及提供商可靠性、延迟和成本。PR26 增加 FastAPI/CLI 查询面、Web UI、PDF 引用导航、状态报告、安装与发布打包。

### 延后事项

批量视觉增强的恢复/限速/预算控制、经过评估后再引入的向量嵌入与混合检索、积累足够人工标签后的风险型自动批准、自动批准随机抽检，以及 Codex SDK 传输仍在 backlog。

旧计划中的 PR 编号不能重复使用；真实合并提交始终具有最高权威。

### 命令与配置示例

以下代码块保持机器可执行形式，不翻译标识符：

```text
query analysis
→ retrieval plan
→ evidence retrieval and selection
→ answer synthesis
→ citation verification
→ final answer or evidence-insufficient refusal
```

---

<!-- lang: en -->
## English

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

See `project-history.md` for individual commits and documentation links.

## Current

### PR24 — Agentic RAG query flow and bilingual documentation

```text
query analysis
→ bounded retrieval plan
→ PR23 lexical search
→ allow-listed evidence catalog
→ structured answer synthesis
→ local citation verification
→ verified report or evidence-insufficient refusal
```

- dry-run-first PowerShell query command;
- no draft retrieval, automatic review, or automatic publication;
- complete Chinese-first bilingual migration for every repository Markdown file;
- documentation-contract checks for synchronized language structure.

### Current validation

The local quality gate passed: formatting and Ruff passed, mypy reported no issues in 119 source files, all 374 pytest tests passed, and `git diff --check` was clean. The dry run sent no question. One anonymous live acceptance run completed 3 bounded searches, produced 19 navigable evidence items, made 2 model calls, and returned an answer that passed local citation verification with 0 errors. GitHub CI remains pending until the pull request is opened.
## Planned

### PR25 — evaluation and regression

- Recall@K and MRR;
- citation correctness and answer faithfulness;
- unsupported-claim rate;
- formula/table recovery checks;
- provider reliability, latency, and cost.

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
