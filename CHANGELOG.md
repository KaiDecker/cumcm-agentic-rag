# 变更日志 / Changelog

<!-- lang: zh-CN -->


本文件按真实合并顺序记录项目变化；更完整背景见 `docs/project-history.md`。

### 未发布 — PR25

新增固定、版本化、完全离线的检索与 Agent 回归评估。默认基准使用公开合成 PaperCard、PR23 词法检索、PR24 Agent 服务和确定性 FakeProvider，计算 Recall@K、Hit@K、MRR、过滤精确匹配、禁止卡片命中、Agent 状态与执行契约、引用策略、引用可导航性、不支持声明率、证据不足拒绝和提示注入探针。

新增 `scripts/evaluate_retrieval_agent.ps1`、机器可读 JSON 报告、基准输入 SHA-256 和默认失败的版本化阈值门。基准不读取 `.env`、`data/private` 或 `data/cards`，不调用网络或真实提供商，也不把引用存在等同于开放域语义忠实。

### 验证

交付环境已通过 11 项评估定向测试，默认离线基准通过；规范化评估集 SHA-256 为 `0a15e9c8600db3bfef8be681a4e62b669fe4a38161133440a8e299842546606d`。完整仓库的格式化、Ruff、mypy、完整 pytest、`git diff --check` 和 GitHub CI 尚待在用户检出中执行。

### 已合并历史

PR24 `c06e6dd` 增加证据约束 Agentic RAG、引用白名单与本地校验、安全拒绝、dry-run-first 命令和全仓库中文优先双语迁移；本地验证为 374 项测试并通过 GitHub Python Quality Gate。PR23 及更早里程碑的摘要保留在英文历史和 `docs/project-history.md` 中。

---

<!-- lang: en -->


This changelog follows the actual merged PR sequence. See
`docs/project-history.md` for fuller context.

## Unreleased — PR25

### Added

- A fixed, versioned, fully offline retrieval and Agent regression benchmark.
- Public synthetic PaperCard specifications and query judgments.
- Recall@K, Hit@K, MRR, exact filter-result, and forbidden-card metrics.
- Agent disposition, execution-contract, citation-policy, citation-navigability,
  unsupported-claim, refusal, and prompt-injection metrics.
- A deterministic FakeProvider that exercises the PR24 service without bypassing
  local citation verification.
- Versioned thresholds, benchmark-input SHA-256, JSON reports, and a failing exit
  code on regression.
- `scripts/evaluate_retrieval_agent.ps1`.

### Security

- The default benchmark reads no `.env`, `data/private`, or `data/cards`.
- It makes no network request and calls no real provider.
- Synthetic provider output is not represented as real model quality.
- Citation presence is not represented as open-domain semantic faithfulness.
- Evaluation cannot authorize PaperCard review or publication.

### Validation

Delivery-environment validation passed 11 evaluation-focused tests and the
default offline benchmark. The canonical evaluation-set SHA-256 was
`0a15e9c8600db3bfef8be681a4e62b669fe4a38161133440a8e299842546606d`.
Formatting, Ruff, mypy, the complete pytest suite, `git diff --check`, and GitHub
CI remain pending in the user's complete checkout.

## 2026-08-05

- **PR24 `c06e6dd`:** added evidence-grounded Agentic RAG planning and synthesis,
  retrieval-generated citation allow-listing, local verification, safe refusal,
  dry-run-first execution, and complete Chinese-first bilingual documentation.
  Local validation reached 374 tests, and the GitHub Python Quality Gate passed.

- **PR23 `b734756`:** added deterministic lexical PaperCard retrieval, metadata
  filtering, field-level explanations, evidence back-links, and private index
  lifecycle management. Local validation reached 360 tests, and the GitHub
  Python quality gate passed before merge.

- **PR22 `8af2d33`:** added fingerprint-bound PaperCard human review, explicit
  publication, independent publication status, private runtime-card protection,
  and project documentation reconstruction. Local validation reached 342 tests,
  and the GitHub Python quality gate passed before merge.

## 2026-08-04

- **PR21 `b0a36f8`:** generated private PaperCard drafts from current
  segmentation with exact chunk evidence and source hashes.
- **PR20 `0ac3a4d`:** rebuilt segmentation from one resolved source per page,
  preferring current approved promotions.
- **PR19 `fbc3ab9`:** promoted current fingerprint-matched, human-approved visual
  page text without overwriting source artifacts.
- **PR18 `cecb08b`:** added append-only visual human adjudication and stale
  decision detection.

## 2026-08-03

- **PR17 `990a72d`:** added generic third-party Codex CLI transport.
- **PR16 `9ec5106`:** added independent text/vision capability routing.
- **PR15 `1956015`:** added OpenAI and Qwen visual enhancement.

## 2026-08-02

- **PR14 `39c6974`:** added provider-neutral LLM abstraction and DeepSeek text
  adapter.
- **PR13 `8ada89f`:** added deterministic visual-review queue.
- **PR12 `92e9b33`:** added PDF manifest workflow.

## 2026-08-01

- **PR11 `65a8b6d`:** added deterministic paper segmentation.
- **PR10 `226e209`:** added PDF corpus audit.

## 2026-07-31

- **PR9 `4b03e23`:** updated project handoff after the PDF pipeline.
- **PR8 `3dc76b3`:** added private PDF ingestion pipeline.
- **PR7 `c20969e`:** added page-aware PDF extraction.
- **PR6 `8bed507`:** added source document registry.
- **PR5 `d3d2ee1`:** added JSON PaperCard repository.

## 2026-07-30

- **PR4 `160ba18`:** added project handoff guide.
- **PR3 `6570e14`:** added PaperCard domain models.
- **PR2 `3d341cd`:** added Python quality-gate workflow.
- **PR1 `3334f23`:** added typed configuration and structured logging.
- **Initialization `8e3da8a`:** created the project structure.
