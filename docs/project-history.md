# 项目历史 / Project History

<!-- lang: zh-CN -->
## 中文

### 历史原则

本文件按实际 Git 合并顺序记录项目，旧计划与真实提交冲突时以提交为准。

### 初始化与 PR1–PR5

初始化建立项目结构。PR1 增加类型化配置与结构化日志；PR2 增加 Python 质量门；PR3 建立 PaperCard 领域模型；PR4 增加项目交接；PR5 增加 JSON PaperCard 仓库。

### PR6–PR13：来源与证据流水线

PR6 注册源文档；PR7 逐页 PDF 提取；PR8 摄取流水线；PR9 更新交接；PR10 语料审计；PR11 确定性分段；PR12 PDF 清单；PR13 视觉复核队列。

### PR14–PR17：LLM 基础设施

PR14 提供商抽象和 DeepSeek 文本；PR15 OpenAI/Qwen 视觉增强；PR16 按文本/视觉能力路由；PR17 通用第三方 Codex CLI 桥接。

### PR18–PR23：人工信任、发布与检索

PR18 视觉人工裁决；PR19 批准页面晋升；PR20 感知晋升结果的分段；PR21 私有 PaperCard 草稿；PR22 指纹绑定人工复核与发布并修复文档；PR23 `b734756` 增加确定性词法检索、过滤、解释和证据回链，验证达到 360 项测试并通过 CI。

### PR24

当前工作增加证据约束 Agentic RAG 查询流程，并把全部 Markdown 文档迁移为中文优先双语格式。本地验证已完成：格式化和 Ruff 通过，mypy 检查 119 个源文件无问题，pytest 374 项通过，`git diff --check` 无错误；dry run 未发送问题，一次匿名实时验收完成 3 条检索、19 条可导航证据和 2 次模型调用，最终回答通过本地引用校验且无错误。GitHub Python Quality Gate 已通过；最终合并提交将在 PR24 合并后填写。

---

<!-- lang: en -->
## English

This document reconstructs the repository's implementation history from Git
commits and surviving feature documentation. It records confirmed facts, not old
conversation plans. Historical test counts are included only when repository
records preserve them.

## Initialization

- **Commit:** `8e3da8a`
- **Change:** initialized the Agentic RAG project structure.
- **Status:** complete.

## PR1 — typed configuration and structured logging

- **Commit/date:** `3334f23`, 2026-07-30.
- Added typed application configuration and structured logging foundations.
- Established environment-driven configuration instead of scattered constants.
- Historical test count is not recoverable from current repository evidence.

## PR2 — Python quality gate

- **Commit/date:** `3d341cd`, 2026-07-30.
- Added CI checks for formatting, linting, typing, and tests.
- Made repository quality checks part of the merge process.
- Historical test count is not recoverable.

## PR3 — PaperCard domain models

- **Commit/date:** `6570e14`, 2026-07-30.
- Added typed PaperCard, source, method, evidence, competition, and academic
  models.
- Added publication readiness rules and historical-availability metadata.
- Related documentation: `card-schema.md`.

## PR4 — project handoff guide

- **Commit/date:** `160ba18`, 2026-07-30.
- Established a session-resume and project-handoff document.
- PR22 later repairs drift by separating stable agent rules, current state,
  roadmap, changelog, and project history.

## PR5 — JSON PaperCard repository

- **Commit/date:** `d3d2ee1`, 2026-07-31.
- Added validated, atomic, human-readable PaperCard JSON persistence.
- Added canonical competition/academic/year paths, filters, duplicate checks,
  and repository errors.
- Related documentation: `card-repository.md`.

## PR6 — source document registry

- **Commit/date:** `8bed507`, 2026-07-31.
- Added typed source registration and duplicate detection for private PDFs and
  web records.
- Defined portable private paths and source identity rules.
- Related documentation: `document-registry.md`.

## PR7 — page-aware PDF extraction

- **Commit/date:** `c20969e`, 2026-07-31.
- Added deterministic page-by-page PDF text extraction and quality statuses.
- Preserved page numbers, diagnostics, evidence level, and source fingerprints.
- Related documentation: `pdf-extraction.md`.

## PR8 — PDF ingestion pipeline

- **Commit/date:** `3dc76b3`, 2026-07-31.
- Connected registration, private PDF handling, extraction, and persistence into
  a repeatable ingestion workflow.
- Related documentation: `pdf-ingestion-pipeline.md`.

## PR9 — PDF-pipeline handoff update

- **Commit/date:** `4b03e23`, 2026-07-31.
- Updated project handoff information after the initial PDF pipeline.
- This documentation-only PR is retained in history even though it did not add a
  runtime stage.

## PR10 — PDF corpus audit

- **Commit/date:** `226e209`, 2026-08-01.
- Added corpus-wide extraction quality classification and review diagnostics.
- Separated ready, review, and blocked documents without changing evidence.
- Related documentation: `pdf-corpus-audit.md`.

## PR11 — deterministic paper segmentation

- **Commit/date:** `65a8b6d`, 2026-08-01.
- Added structural section detection and page-aware evidence chunks.
- Added deterministic policy, chunk identity, metrics, and source hash binding.
- Related documentation: `paper-segmentation.md`.

## PR12 — PDF manifest workflow

- **Commit/date:** `92e9b33`, 2026-08-02.
- Added convention-based manifest generation and ingestion commands.
- Improved repeatable private-corpus registration without committing private
  source metadata.
- Related documentation: `pdf-manifest-workflow.md`.

## PR13 — visual-review queue

- **Commit/date:** `8ada89f`, 2026-08-02.
- Added deterministic selection of suspicious PDF pages for visual review.
- Recorded issue types and queue state without automatically calling a model.
- Related documentation: `visual-review-queue.md`.

## PR14 — provider-neutral LLM abstraction

- **Commit/date:** `39c6974`, 2026-08-02.
- Added common provider requests/responses, structured output, configuration,
  retries, timeouts, errors, factory construction, and DeepSeek text support.
- Removed business-layer dependence on one provider API.
- Related documentation: `llm-provider-abstraction.md`.

## PR15 — OpenAI and Qwen visual enhancement

- **Commit/date:** `1956015`, 2026-08-03.
- Added official OpenAI Responses and Qwen/DashScope visual adapters.
- Added PDF page rendering, dry-run-first execution, structured visual artifacts,
  provenance, and review-required states.
- Preserved original PDFs and extracted text.
- Recorded historical baseline: 245 tests passed.
- Related documentation: `openai-visual-enhancement.md` and
  `qwen-visual-enhancement.md`.

## PR16 — capability-based provider routing

- **Commit/date:** `9ec5106`, 2026-08-03.
- Split text and vision routing and introduced `openai`, `deepseek_qwen`, and
  `qwen` profiles.
- Added independent models, endpoints, key variables, output limits, dry-run
  inspection, explicit overrides, and conflict checks.
- Kept the legacy provider setting and prohibited silent fallback.
- Recorded historical baseline: 254 tests passed.
- Related documentation: `llm-capability-routing.md`.

## PR17 — generic third-party Codex CLI bridge

- **Commit/date:** `990a72d`, 2026-08-03.
- Added a generic `codex exec` transport using the user's own Codex provider
  configuration.
- Supported text, images, JSON Schema, local validation, temporary workspaces,
  executable detection, and distinct third-party provenance.
- Used read-only sandboxing, no approval, and ephemeral sessions.
- Recorded historical baseline: 265 tests passed.
- Related documentation: `third-party-codex-bridge.md`.

## PR18 — visual-enhancement human adjudication

- **Commit/date:** `cecb08b`, 2026-08-04.
- Added `list`, `show`, `approve`, `reject`, `request-correction`, and `add-note`.
- Added an append-only private review ledger, deterministic event identity,
  exact visual-artifact hash binding, idempotency, and stale-decision handling.
- Added source-language and retry policy refinements discovered through manual
  acceptance.
- Related documentation: `visual-review-adjudication.md`.

## PR19 — approved visual-page promotion

- **Commit/date:** `fbc3ab9`, 2026-08-04.
- Added private downstream page text only for current, fingerprint-matched,
  human-approved visual artifacts.
- Did not overwrite extraction, visual artifacts, or review history.
- Defaulted to dry run and reused identical promotions.
- Recorded repository baseline: 308 tests passed.
- Related documentation: `approved-visual-promotion.md`.

## PR20 — promotion-aware segmentation

- **Commit/date:** `0ac3a4d`, 2026-08-04.
- Resolved exactly one current text source per page before segmentation.
- Preferred valid approved promotions and otherwise retained ordinary extraction
  with explicit warnings.
- Persisted page-source manifests and required explicit overwrite to rebuild old
  segmentation artifacts.
- Recorded repository baseline: 308 tests passed.
- Related documentation: `promotion-aware-segmentation.md`.

## PR21 — segmentation-aware private PaperCard drafts

- **Commit/date:** `b0a36f8`, 2026-08-04.
- Added deterministic evidence selection and structured text-model generation
  from current segmentation.
- Required exact chunk citations for model-derived methods.
- Bound private drafts to segmentation, manifest, prompt/input, provider/model,
  token limits, and embedded-card hashes.
- Reused unchanged drafts and archived explicitly replaced versions.
- Kept all generated cards private with `review_status=draft`.
- Recorded repository baseline: 329 tests passed.
- Related documentation: `segmentation-aware-card-drafts.md`.

## PR22 — PaperCard review, publication, and documentation repair

- **Commit/date:** `8af2d33`, 2026-08-05.
- Added fingerprint-bound PaperCard review and explicit human publication.
- Added deterministic source/evidence verification, append-only ledger,
  publication provenance, warning acknowledgement, stale decision handling, and
  idempotent publication.
- Added independent `published=yes|no` status and kept local formal cards ignored
  by Git.
- Reconstructed PR1–PR21 history, repaired the roadmap/handoff split, and added
  `AGENTS.md`, documentation index, architecture/security docs, PR template, and
  a PowerShell context-export helper.
- Recorded local validation: 342 tests passed; GitHub Python quality gate passed.
- Related documentation: `paper-card-review-publication.md`.

## PR23 — lexical retrieval and metadata filters

- **Commit/date:** `b734756`, 2026-08-05.
- Added deterministic BM25-style search over only `published` or `trusted`
  PaperCards.
- Added strict metadata filters, field-level score explanations, method evidence
  back-links, private corpus/configuration fingerprints, stale-index refusal, and
  idempotent builds.
- Kept the index private and introduced no embedding-provider dependency.
- Recorded local validation: 360 tests passed; GitHub Python quality gate passed.
- Related documentation: `paper-card-lexical-retrieval.md`.

## PR24 — evidence-grounded Agentic RAG and bilingual documentation

- **Target branch:** `feat/agentic-rag-query-flow`.
- Adds structured planning and synthesis above the PR23 retrieval contract.
- Adds bounded multi-query retrieval, an allow-listed evidence catalog, stable
  citation IDs, and local citation verification.
- Returns `insufficient_evidence` instead of exposing unsupported claims.
- Migrates every human-facing Markdown file to complete Chinese-first bilingual
  content and enforces the language order in tests.
- Local validation completed: formatting and Ruff passed; mypy reported no issues in 119 source files; 374 pytest tests passed; and `git diff --check` was clean. The dry run sent no question. One anonymous live acceptance run completed 3 searches, produced 19 navigable evidence items, made 2 model calls, returned `answered`, and passed local citation verification with 0 errors. The GitHub Python Quality Gate passed; the merge commit remains pending.
