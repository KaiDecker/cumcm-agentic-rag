# 项目交接 / Project Handoff

<!-- lang: zh-CN -->
## 中文

### 当前状态

- 默认分支：`main`
- 当前 main：`b734756 feat(retrieval): add lexical PaperCard search and filters (#23)`
- 活动分支：`feat/agentic-rag-query-flow`
- 已确认基线：360 项测试通过，PR23 GitHub Python 质量门通过
- PR24 本地验证：格式化与 Ruff 通过；mypy 检查 119 个源文件无问题；pytest 374 项通过；`git diff --check` 无错误。dry run 确认索引为 current 且未发送问题。一次使用本地忽略语料的匿名实时验收完成 3 条有界检索、19 条可导航证据和 2 次模型调用，最终状态为 answered，本地引用验证通过且错误数为 0。GitHub CI 待 PR 创建后执行。

开始工作前先读 `../AGENTS.md`，历史见 `project-history.md`，后续计划见 `roadmap.md`。

### 项目目标与当前架构

系统是可审计的数学建模研究与决策支持工具。当前证据流水线从私有 PDF、注册表、提取、审计、分段、视觉复核、人工裁决、页面晋升、重新分段、PaperCard 草稿、人工复核发布，延伸到 PR23 的词法检索。PR24 正在增加：查询分析、检索计划、证据选择、回答合成、本地引用校验以及 `insufficient_evidence` 拒绝。

### 已完成里程碑

PR1–PR22 的提交保持不变；PR23 已以 `b734756` 合并并完成词法检索。PR24 是当前里程碑。

### 私有语料和信任边界

仓库只保留匿名历史汇总；实时数量必须从本地被忽略产物读取。原始 PDF 对公式、表格、图、代码仍是最高权威。模型输出是候选。只有 `published`/`trusted` PaperCard 可被检索；草稿、仅审核未发布和归档卡片被服务边界排除。

### PR24 范围

PR24 复用 PR23 检索和现有结构化 LLM 接口，形成有界的两阶段模型流程：规划与合成。模型只能引用检索阶段生成的 allow-list citation ID；本地校验失败时丢弃回答性内容并返回证据不足。命令默认 dry run，显式 `-Execute` 才调用模型。

本 PR 还将所有面向人的 Markdown 文档迁移为中文优先双语格式，并通过测试强制中文标记位于英文标记之前。

### 验证与继续工作

本地完整质量门、dry run 和一次匿名显式模型查询均已完成。合成测试还覆盖未知引用拒绝、空证据安全拒绝和 stale 索引阻断。创建 PR 后仍需记录 GitHub CI 结果。不得提交 `.env`、`data/private` 或 `data/cards`。

PR25 将建立检索与 Agent 回归评估，包括 Recall@K、MRR、引用正确性、忠实度和不支持声明率。

### 命令与配置示例

以下代码块保持机器可执行形式，不翻译标识符：

```text
private PDF
→ document registry and manifest
→ page-aware extraction
→ corpus audit and deterministic segmentation
→ visual-review queue
→ capability-routed visual enhancement
→ fingerprint-bound human visual adjudication
→ approved visual-page promotion
→ promotion-aware re-segmentation
→ private PaperCard draft generation
→ fingerprint-bound PaperCard review and publication
→ deterministic lexical retrieval and metadata filters
→ PR24: evidence-grounded Agentic RAG query flow
→ later: evaluation, API/UI/release
```

```text
openai
  text   → OpenAI
  vision → OpenAI

deepseek_qwen
  text   → DeepSeek
  vision → Qwen

qwen
  text   → Qwen
  vision → Qwen

third_party_codex
  text   → user's Codex CLI configuration
  vision → user's Codex CLI configuration
```

```text
AI-generated private draft
→ deterministic structural/provenance report
→ reviewer compares claims with cited evidence and original PDF
→ exact-byte approval
→ fresh publication-time verification
→ published PaperCard
```

```powershell
.\scripts\format.ps1
.\scripts\lint.ps1
.\scripts\test.ps1
git diff --check
```

---

<!-- lang: en -->
## English

**Last updated:** 2026-08-05
**Repository:** `KaiDecker/cumcm-agentic-rag`
**Default branch:** `main`
**Current main:** `b734756 feat(retrieval): add lexical PaperCard search and filters (#23)`
**Active PR24 branch:** `feat/agentic-rag-query-flow`
**Confirmed main baseline:** 360 tests passed; GitHub Python quality gate passed
**PR24 local validation:** formatting and Ruff passed; mypy reported no issues in 119 source files; 374 pytest tests passed; and `git diff --check` was clean. The dry run confirmed a current index without sending the question. One anonymous live acceptance run over the ignored local corpus completed 3 bounded searches, produced 19 navigable evidence items, made 2 model calls, returned `answered`, and passed local citation verification with 0 errors. GitHub CI remains pending until the PR is opened.

Read `../AGENTS.md` first for persistent collaboration and delivery rules. Read
`project-history.md` for PR1–PR23 history and `roadmap.md` for future work.

## Purpose

The project is an auditable Agentic RAG system for mathematical-modeling
research and decision support. It is not an automatic competition-answer
generator. Evidence provenance, historical availability, uncertainty, and human
review are required design properties.

## Current architecture

```text
private PDF
→ document registry and manifest
→ page-aware extraction
→ corpus audit and deterministic segmentation
→ visual-review queue
→ capability-routed visual enhancement
→ fingerprint-bound human visual adjudication
→ approved visual-page promotion
→ promotion-aware re-segmentation
→ private PaperCard draft generation
→ fingerprint-bound PaperCard review and publication
→ deterministic lexical retrieval and metadata filters
→ PR24: evidence-grounded Agentic RAG query flow
→ later: evaluation, API/UI/release
```

The original PDF is the highest-authority source for formulas, tables, diagrams,
and code. Model output is derived evidence and never silently overwrites source
artifacts.

## Completed milestones

| PR | Milestone | Commit | Status |
|---:|---|---|---|
| 1 | Typed configuration and structured logging | `3334f23` | Complete |
| 2 | Python quality gate | `3d341cd` | Complete |
| 3 | PaperCard domain models | `6570e14` | Complete |
| 4 | Project handoff guide | `160ba18` | Complete |
| 5 | JSON PaperCard repository | `d3d2ee1` | Complete |
| 6 | Source document registry | `8bed507` | Complete |
| 7 | Page-aware PDF extraction | `c20969e` | Complete |
| 8 | PDF ingestion pipeline | `3dc76b3` | Complete |
| 9 | PDF-pipeline handoff update | `4b03e23` | Complete |
| 10 | PDF corpus audit | `226e209` | Complete |
| 11 | Deterministic paper segmentation | `65a8b6d` | Complete |
| 12 | PDF manifest workflow | `92e9b33` | Complete |
| 13 | Visual-review queue | `8ada89f` | Complete |
| 14 | Provider-neutral LLM abstraction | `39c6974` | Complete |
| 15 | OpenAI and Qwen visual enhancement | `1956015` | Complete |
| 16 | Capability-based routing | `9ec5106` | Complete |
| 17 | Third-party Codex CLI bridge | `990a72d` | Complete |
| 18 | Visual human adjudication | `cecb08b` | Complete |
| 19 | Approved visual-page promotion | `fbc3ab9` | Complete |
| 20 | Promotion-aware segmentation | `0ac3a4d` | Complete |
| 21 | Private PaperCard drafts | `b0a36f8` | Complete |
| 22 | PaperCard review/publication and docs repair | `8af2d33` | Complete |
| 23 | Lexical retrieval and metadata filters | `b734756` | Complete |
| 24 | Evidence-grounded Agentic RAG and bilingual documentation | pending | Current |

## Current LLM routing

```text
openai
  text   → OpenAI
  vision → OpenAI

deepseek_qwen
  text   → DeepSeek
  vision → Qwen

qwen
  text   → Qwen
  vision → Qwen

third_party_codex
  text   → user's Codex CLI configuration
  vision → user's Codex CLI configuration
```

Text and vision may use different provider settings. There is no silent
fallback. Third-party Codex provenance remains distinct from official OpenAI
calls.

## Current private-corpus boundary

Repository records preserve the following historical aggregate only:

- accepted private corpus: 108 PDFs from 2018–2024;
- before later local processing, corpus audit recorded 75 ready, 33 review, and
  0 blocked;
- initial visual-review queue recorded 134 issue items across 33 documents.

Live counts must be read from the user's local ignored artifacts. Do not infer
current private state from this document or old conversation notes. Exact private
identifiers, hashes, content, warnings, and reviewer notes must remain uncommitted.

## PR22 result

PR22 added:

- `list`, `show`, `approve`, `reject`, `request-correction`, `add-note`, and
  `publish` for private PaperCard drafts;
- deterministic checks of draft payload, publication fields, current
  segmentation, current input manifest, included chunk IDs, and method evidence;
- explicit warning acknowledgement;
- append-only JSONL review ledger and CSV projection;
- decision attribution as `human`, `automated_verifier`, or `human_override`;
- stale-decision detection from exact draft SHA-256;
- human-only publication authorization;
- atomic public-card write, private publication provenance, rollback on
  provenance failure, and idempotent reuse;
- reconstructed PR1–PR21 documentation and durable documentation rules.

PR22 does not call a model, automatically review real private artifacts, or
automatically publish existing drafts. Retrieval begins in PR23.

## PaperCard trust boundary

```text
AI-generated private draft
→ deterministic structural/provenance report
→ reviewer compares claims with cited evidence and original PDF
→ exact-byte approval
→ fresh publication-time verification
→ published PaperCard
```

An automated verifier can produce a review event for future measurement, but it
cannot authorize publication. Approval becomes stale when draft bytes change.
Changing segmentation or the input manifest blocks publication even if the draft
file itself did not change.

## Public/private boundary

Safe to commit:

- code, schemas, synthetic tests, and public documentation;
- fictional IDs and content;
- aggregate anonymous acceptance results;
- reviewed summary cards that do not reproduce full private source text.

Keep private:

- PDFs, images, extraction, segmentation, manifests, visual artifacts;
- visual and card review ledgers;
- promoted pages, PaperCard drafts, publication provenance, and lexical indexes;
- private identifiers, exact hashes, review notes, model outputs, and `.env`.

## PR23 result

PR23 added a deterministic lexical baseline over only `published` and `trusted`
PaperCards. The private index binds to the exact eligible-card corpus and ranking
configuration, supports strict metadata filters and explainable BM25-style
ranking, returns method evidence back-links, refuses missing or stale indexes,
and has no embedding-provider dependency.

## PR24 scope

PR24 adds structured planning and synthesis around the PR23 retrieval contract.
The service executes bounded lexical searches, converts retrieved method locations
into an allow-listed evidence catalog, asks the model to reference only catalog
citation IDs, and verifies every ID locally. Invalid or absent evidence yields
`insufficient_evidence`; the Agent never reads drafts, reviews, or publishes cards.
Commands remain dry-run-first. PR24 also migrates all human-facing Markdown to
complete Chinese-first bilingual content and adds a documentation contract.

## Validation before merge

Run in the complete checkout:

```powershell
.\scripts\format.ps1
.\scripts\lint.ps1
.\scripts\test.ps1
git diff --check
```

Then perform limited Agent acceptance without exposing private card content:

1. run the query command without `-Execute` and confirm `question_sent: false`;
2. confirm a missing or stale lexical index blocks the Agent before a model call;
3. execute one deliberately selected query with an accepted text-provider route;
4. inspect the bounded search plan, search traces, and evidence catalog;
5. confirm every final claim references an existing catalog citation ID;
6. test an unknown citation with synthetic data and confirm the final status is
   `insufficient_evidence`;
7. confirm an empty evidence catalog skips synthesis and refuses safely;
8. retain exact private titles, identifiers, hashes, prompts, and result content locally.

Before merge, retain the exact anonymous local validation recorded at the top and
add the GitHub CI result after the pull request is opened.

## Next milestone

PR25 is retrieval and Agent regression evaluation. It will version synthetic or
public query sets and measure Recall@K, MRR, filter accuracy, citation validity,
answer faithfulness, unsupported-claim rate, and evidence-insufficient behavior.

## Session resume checklist

1. Read `AGENTS.md`, this file, `roadmap.md`, and `CHANGELOG.md`.
2. Run `git branch --show-current`, `git status --short`, and recent `git log`.
3. Confirm the real main HEAD and reconcile it with this file.
4. Activate `.venv` and run the quality baseline.
5. Never stage `.env` or `data/private`.
6. Use synthetic fixtures for automated tests.
7. Never auto-adjudicate or auto-publish real private artifacts.
8. Never allow draft, reviewed-but-unpublished, or archived cards into retrieval.
9. Keep every human-facing Markdown file complete, Chinese-first, and bilingual.
10. Reject unknown citations and preserve `insufficient_evidence` behavior.
11. Update docs and exact validation before every merge.
12. Use `scripts/export-agent-context.ps1` when a later conversation lacks local
    files; do not upload a repository ZIP.
