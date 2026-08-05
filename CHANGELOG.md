# 变更日志 / Changelog

<!-- lang: zh-CN -->
## 中文

本文件按真实合并顺序记录项目变化；更完整背景见 `docs/project-history.md`。

### 未发布 — PR24

新增证据约束的 Agentic RAG 查询流程：结构化查询规划、受限词法检索、证据目录、结构化回答草案、本地引用白名单校验，以及证据不足时的安全拒绝。新增 dry-run-first 的 PowerShell 查询命令和合成测试。

本 PR 同时把仓库根目录、`.github/` 与 `docs/` 下的全部 Markdown 文档迁移为中文优先、英文完整对应的双语格式，并增加文档契约测试。

安全方面，用户问题、检索文本和模型输出均被视为不可信数据；模型不能创造引用；missing/stale 索引会阻止查询；只有来自 PR23 检索结果的证据 ID 可以进入最终报告。

### 本地验证

- 格式化和 Ruff 通过。
- mypy 检查 119 个源文件无问题。
- pytest 共 374 项通过。
- `git diff --check` 无错误。
- dry run 确认索引为 `current` 且 `question_sent=false`。
- 一次使用本地忽略语料的匿名实时验收执行了 3 条有界检索，生成 19 条可导航证据并完成规划、合成两次模型调用；最终状态为 `answered`，本地引用验证有效且错误数为 0。
- GitHub CI 待 PR 创建后执行。
### 已合并历史

PR23 `b734756` 增加确定性 PaperCard 词法检索、元数据过滤、字段贡献解释、证据回链和私有索引生命周期；本地验证为 360 项测试并通过 GitHub Python 质量门。PR22 及更早里程碑的摘要保留在英文历史和 `docs/project-history.md` 中。

---

<!-- lang: en -->
## English

This changelog follows the actual merged PR sequence. See
`docs/project-history.md` for fuller context.

## Unreleased — PR24

### Added

- Structured Agentic RAG planning and synthesis above the PR23 lexical retrieval contract.
- Bounded multi-query retrieval, deterministic evidence catalogs, and stable citation IDs.
- Local allow-list citation verification with `insufficient_evidence` fallback.
- Dry-run-first PowerShell query command with explicit provider execution.
- Complete Chinese-first bilingual migration for all repository Markdown documentation.
- Documentation-contract checks for bilingual markers and language order.

### Security

- User questions, indexed text, evidence catalogs, and model outputs are untrusted data.
- Models cannot create accepted citations; only retrieval-generated IDs are allowed.
- Missing or stale indexes block the Agent flow.
- Invalid citations discard answer-bearing content instead of exposing unsupported claims.

### Validation

- Formatting and Ruff passed.
- mypy reported no issues in 119 source files.
- All 374 pytest tests passed.
- `git diff --check` was clean.
- The dry run confirmed `index_state=current` and `question_sent=false`.
- One anonymous live acceptance run over the ignored local corpus executed 3 bounded searches, produced 19 navigable evidence items, and completed planning and synthesis model calls. The final status was `answered`; local citation verification was valid with 0 errors.
- GitHub CI remains pending until the pull request is opened.
## 2026-08-05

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
