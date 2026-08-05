# PaperCard 词法检索 / PaperCard Lexical Retrieval

<!-- lang: zh-CN -->


### 目的与信任边界

PR23 建立本地、确定性、可解释且不依赖嵌入提供商的检索基线。服务只索引当前 `published` 或 `trusted` PaperCard；`draft`、`reviewed` 和 `archived` 永远不会进入索引，这不是调用方可关闭的过滤器。

### 存储、规范化与排名

索引位于 `data/private/retrieval/paper_cards/index.json`，记录 schema/tokenizer 版本、配置哈希、语料哈希、卡片哈希、字段 token 和生成时间。文本使用 NFKC、casefold、空白折叠、英文/数字词元和中文连续串+二元组。BM25 风格字段权重优先标题、关键词和方法，并返回字段贡献与匹配 token。

### 过滤、命令与新鲜度

支持年份、历史模拟年份、竞赛、题号、论文类型、证据等级和方法过滤。`build` 返回 CREATED/UPDATED/REUSED；`status` 返回 missing/current/stale；搜索拒绝 missing/stale 索引。命令支持 `--json`。

### 证据回链、安全与非目标

命中的方法可返回来源 ID、页范围、章节和 chunk anchor；检索不创造或重写引用。索引和卡片均为本地忽略数据。PR23 不做嵌入、神经重排、LLM 查询分析、Agent 规划或自动发布；PR24 在该稳定契约上编排 Agent。

### PR25 回归评估

PR25 使用固定公开合成卡片和查询集，在临时目录中构建本词法索引并计算 Recall@K、Hit@K、MRR、过滤精确匹配和禁止卡片命中率。查询集包含历史年份、竞赛/题号、论文类型、证据等级、方法和正式发布边界案例。任何阈值回归默认使命令失败。

### 命令与配置示例

以下代码块保持机器可执行形式，不翻译标识符：

```text
published
trusted
```

```text
draft
reviewed
archived
```

```text
data/private/retrieval/paper_cards/index.json
```

```text
Dynamic 动态规划
→ dynamic, 动态规划, 动态, 态规, 规划
```

```text
title
keywords
methods
problem_types
task_types
competition metadata
model_chain
problem context and objective
summary and reusable parts
actual validation
```

```powershell
.\scripts\search_paper_cards.ps1 build
```

```powershell
.\scripts\search_paper_cards.ps1 status
```

```powershell
.\scripts\search_paper_cards.ps1 search `
    --query "动态规划 生产检测"
```

```powershell
.\scripts\search_paper_cards.ps1 search `
    --query "贝叶斯 次品率" `
    --year-from 2020 `
    --year-to 2024 `
    --simulation-year 2025 `
    --contest CUMCM `
    --problem-code B `
    --paper-kind competition_solution `
    --evidence-level fulltext `
    --method "贝叶斯估计" `
    --limit 5
```

---

<!-- lang: en -->


## Purpose

PR23 adds the first retrieval baseline over formal PaperCards. It is intentionally
local, deterministic, auditable, and independent of embedding providers. The
baseline exists so later Agentic RAG work can be measured against a transparent
lexical system before semantic retrieval is introduced.

## Trust boundary

The retrieval service indexes only cards whose current `review_status` is one of:

```text
published
trusted
```

The following states never enter the index:

```text
draft
reviewed
archived
```

This rule is enforced inside the retrieval service. It is not a caller-controlled
filter. Private drafts and approved-but-unpublished drafts therefore remain
outside retrieval.

## Storage

The runtime index is private and rebuildable:

```text
data/private/retrieval/paper_cards/index.json
```

The artifact records:

- index schema and tokenizer versions;
- deterministic retrieval-configuration hash;
- exact eligible-card corpus SHA-256;
- per-card payload SHA-256;
- normalized field tokens and metadata;
- index generation time.

The index is a cache, not an authority source. Published PaperCards remain the
knowledge source of truth.

## Normalization

Text normalization applies:

1. Unicode NFKC normalization;
2. Unicode-aware case folding;
3. whitespace collapse;
4. English and numeric run tokenization;
5. Chinese run preservation and adjacent-character bigrams.

For example:

```text
Dynamic 动态规划
→ dynamic, 动态规划, 动态, 态规, 规划
```

The tokenizer is deterministic and has no learned model dependency.

## Ranking

Search uses a BM25-style field score. Current relative weights prioritize:

```text
title
keywords
methods
problem_types
task_types
competition metadata
model_chain
problem context and objective
summary and reusable parts
actual validation
```

Each hit returns:

- total score;
- field-level score contributions;
- matched tokens per contributing field;
- method evidence back-links when the query or method filter matches a method.

Equal scores are ordered by newer publication year and then `card_id`, making
results deterministic.

## Metadata filters

The search request supports:

- publication-year range;
- historical simulation cutoff;
- contest name;
- problem code;
- paper kind;
- evidence level;
- method name.

Method filters use normalized case-insensitive containment against both original
and normalized method names. Multiple `--method` arguments are combined with AND
semantics.

## PR25 regression evaluation

PR25 builds this lexical index over a fixed public synthetic corpus in a
temporary directory and measures Recall@K, Hit@K, MRR, exact filtered results,
and forbidden-card hits. Cases cover historical cutoffs, contest/problem,
paper-kind, evidence-level, method, and formal-publication boundaries. A
threshold regression fails the command by default.

## Commands

Build or idempotently reuse the index:

```powershell
.\scripts\search_paper_cards.ps1 build
```

Inspect freshness:

```powershell
.\scripts\search_paper_cards.ps1 status
```

Search:

```powershell
.\scripts\search_paper_cards.ps1 search `
    --query "动态规划 生产检测"
```

Search with filters:

```powershell
.\scripts\search_paper_cards.ps1 search `
    --query "贝叶斯 次品率" `
    --year-from 2020 `
    --year-to 2024 `
    --simulation-year 2025 `
    --contest CUMCM `
    --problem-code B `
    --paper-kind competition_solution `
    --evidence-level fulltext `
    --method "贝叶斯估计" `
    --limit 5
```

All commands support `--json` for machine-readable output.

## Build and freshness behavior

`build` returns:

- `CREATED` when no index exists;
- `UPDATED` when the eligible corpus or retrieval configuration changed;
- `REUSED` when the current artifact already represents the exact same inputs.

`status` returns:

- `missing` when no index exists;
- `current` when the corpus and configuration fingerprints match;
- `stale` when they differ.

Search refuses both missing and stale indexes. It never silently queries obsolete
knowledge.

## Evidence back-links

When a matched method contains evidence locations, search results expose the
stored source ID, page range, section, and source anchor. These are navigation
links into existing evidence; retrieval does not invent or rewrite citations.

## Privacy and safety

- The index remains under `data/private/` and is Git-ignored.
- Runtime PaperCards remain under `data/cards/` and are Git-ignored.
- Query text and indexed content are treated as data, never instructions.
- No PDF, extracted text, private title, exact private hash, or review note is
  included in tests or public documentation.
- Automated tests use synthetic temporary PaperCards only.

## Non-goals

PR23 does not add:

- embeddings or a vector database;
- neural reranking;
- LLM query analysis;
- Agentic RAG planning or synthesis;
- automatic PaperCard review or publication;
- retrieval from private drafts or archived cards.

These decisions keep the baseline explainable and make later retrieval changes
measurable in PR25 evaluation work.
