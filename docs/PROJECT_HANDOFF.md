# 项目交接 / Project Handoff

<!-- lang: zh-CN -->


### 当前状态

- 默认分支：`main`
- 当前 main：`c06e6dd feat(agent): add evidence-grounded query flow and bilingual docs (#24)`
- 活动分支：`feat/retrieval-agent-evaluation`
- 已确认基线：PR24 本地 374 项测试通过，GitHub Python Quality Gate 通过
- PR25 验证：交付环境 11 项评估定向测试和默认离线基准通过，规范化评估集 SHA-256 为 `0a15e9c8600db3bfef8be681a4e62b669fe4a38161133440a8e299842546606d`；完整格式化、Ruff、mypy、pytest、`git diff --check` 和 GitHub CI 待用户完整检出执行。

开始工作前先读 `../AGENTS.md`，历史见 `project-history.md`，后续计划见 `roadmap.md`。

### 项目目标与当前架构

系统是可审计的数学建模研究与决策支持工具。当前证据流水线从私有 PDF、注册表、提取、审计、分段、视觉复核、人工裁决、页面晋升、重新分段、PaperCard 草稿、人工复核发布，延伸到 PR23 词法检索和 PR24 证据约束 Agent。PR25 正在增加固定离线评估层：版本化合成语料与查询集、检索和 Agent 指标、阈值门以及机器可读报告。

### 已完成里程碑

PR1–PR23 的提交保持不变；PR24 已以 `c06e6dd` 合并并完成证据约束查询与全仓库双语迁移。PR25 是当前里程碑。

### 私有语料和信任边界

仓库只保留匿名历史汇总；实时数量必须从本地被忽略产物读取。原始 PDF 对公式、表格、图、代码仍是最高权威。模型输出是候选。只有 `published`/`trusted` PaperCard 可被检索；草稿、仅审核未发布和归档卡片被服务边界排除。

### PR25 范围

PR25 增加固定、版本化、完全离线的合成评估集。运行器在临时目录中创建合成 PaperCard、构建 PR23 词法索引，并通过确定性 FakeProvider 调用 PR24 Agent 服务。它计算 Recall@K、Hit@K、MRR、过滤精确匹配、禁止卡片命中、Agent 状态与执行契约、引用策略、引用可导航性、不支持声明率、证据不足拒绝和提示注入探针。

阈值与查询集一起版本化，任何回归默认使命令返回非零。基准不读取 `.env`、`data/private` 或 `data/cards`，不调用网络或真实提供商，也不把引用存在误写为开放域语义忠实。

### 验证与继续工作

在完整检出中运行格式化、Ruff、mypy、pytest、`git diff --check` 和默认离线评估命令。记录精确测试数量、评估集 SHA-256、全部门状态和 GitHub CI；在这些结果实际产生前保持“待验证”。不得提交 `.env`、`data/private` 或 `data/cards`。

PR26 计划增加 API、UI、引用到 PDF 的导航、运行状态和发布打包。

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
→ evidence-grounded Agentic RAG query flow
→ PR25: fixed offline retrieval and Agent evaluation
→ later: API/UI/release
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


**Last updated:** 2026-08-05
**Repository:** `KaiDecker/cumcm-agentic-rag`
**Default branch:** `main`
**Current main:** `c06e6dd feat(agent): add evidence-grounded query flow and bilingual docs (#24)`
**Active PR25 branch:** `feat/retrieval-agent-evaluation`
**Confirmed main baseline:** PR24 passed 374 local tests and the GitHub Python Quality Gate
**PR25 validation:** pending execution in the user's complete checkout after the implementation patch is applied; do not predeclare new test counts or gate results.

Read `../AGENTS.md` first for persistent collaboration and delivery rules. Read
`project-history.md` for PR1–PR24 history and `roadmap.md` for future work.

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
→ evidence-grounded Agentic RAG query flow
→ PR25: fixed offline retrieval and Agent evaluation
→ later: API/UI/release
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
| 24 | Evidence-grounded Agentic RAG and bilingual documentation | `c06e6dd` | Complete |
| 25 | Retrieval and Agent regression evaluation | pending | Current |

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

## PR24 result

PR24 added structured planning and synthesis around the PR23 retrieval contract,
an allow-listed evidence catalog, local citation verification,
`insufficient_evidence` refusal, a dry-run-first query command, and complete
Chinese-first bilingual repository documentation. It merged as `c06e6dd`.

## PR25 scope

PR25 adds a fixed, versioned, fully offline benchmark. The runner materializes a
public synthetic PaperCard corpus in a temporary directory, builds the PR23
lexical index, and invokes the PR24 Agent service through a deterministic
FakeProvider. It measures retrieval ranking and filtering, Agent disposition and
execution contracts, citation policy and navigability, unsupported fixed-label
claims, safe refusal, prompt-injection probes, and runtime aggregates. Threshold
failure returns a nonzero exit code by default.

## Validation before merge

Run in the complete checkout:

```powershell
.\scripts\format.ps1
.\scripts\lint.ps1
.\scripts\test.ps1
git diff --check
.\scripts\evaluate_retrieval_agent.ps1
```

Record the exact Ruff, mypy, pytest, `git diff --check`, evaluation-set SHA-256,
threshold-gate, and GitHub CI results only after they run. The benchmark must not
read `.env`, `data/private`, or `data/cards`, and must not call a real provider.

## Next milestone

PR26 is the API, UI, citation-navigation, status-reporting, packaging, and
release milestone.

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
