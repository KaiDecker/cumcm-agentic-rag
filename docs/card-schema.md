# 卡片领域模型 / Card Domain Model

<!-- lang: zh-CN -->
## 中文

### 设计目标

知识库区分以来源为中心的 PaperCard 和未来以决策复用为中心的 MethodCard。当前领域模型包含 `PaperCard`、`PaperSource`、`EvidenceLocation`、`MethodMention` 与 `PaperMethodLink`。

### PaperCard 与来源

竞赛论文和学术论文共享同一 PaperCard schema，由 `paper_kind` 决定竞赛或学术元数据块。每张卡至少有一个来源，并明确记录 `metadata_only`、`abstract_only`、`partial_text`、`image_only` 或 `fulltext` 证据等级；仅有 URL 不能推断证据完整性。

### 历史模拟

默认情况下，年份 `Y` 发布的论文从 `Y+1` 才可用于历史模拟。检索必须在排名前应用该规则。

### 方法与关系

`MethodMention` 记录方法在某篇论文中的具体角色、用途、置信度和证据位置，不承担通用方法教程。`PaperMethodLink` 为未来多对多聚合保留结构。

### 复核生命周期与发布准备度

状态为 `draft → reviewed → published → trusted`，并可转入 `archived`。草稿允许不完整；`publication_issues()` 报告摘要、问题类型、模型链、方法、验证和可复用部分等缺失项，避免低质量内容被静默发布。

### 命令与配置示例

以下代码块保持机器可执行形式，不翻译标识符：

    publication_year: 2018
    available_for_simulation_from: 2019
    name: 蒙特卡洛模拟
    role: uncertainty_analysis
    used_for: 分析随机故障下的调度策略稳定性
    confidence: 0.95
    one paper -> many methods
    one method -> many papers
    draft -> reviewed -> published -> trusted
                                  \-> archived

---

<!-- lang: en -->
## English

## Design goals

The knowledge base distinguishes between source-centered paper records and
decision-centered reusable methods.

The first implementation includes:

- `PaperCard`
- `PaperSource`
- `EvidenceLocation`
- `MethodMention`
- `PaperMethodLink`

A complete `MethodCard` model will be introduced after ingestion and method
aggregation have been validated against real papers.

## PaperCard

`PaperCard` is the single schema used for both competition papers and academic
research papers.

The `paper_kind` field determines which metadata block is required:

- `competition_solution`
- `academic_research`

Competition papers emphasize complete problem-solving workflows, subquestion
dependencies, implementation, validation, and writing structure.

Academic papers emphasize method contributions, baselines, assumptions,
theoretical support, and reproducibility.

Both remain papers and share the same source, evidence, method, validation, and
review fields.

## PaperSource

Each card must contain at least one source.

Supported source types:

- `uploaded_pdf`
- `web_page`
- `doi`
- `academic_api`
- `manual`

Evidence level records what content was actually available:

- `metadata_only`
- `abstract_only`
- `partial_text`
- `image_only`
- `fulltext`

Evidence level must not be inferred from the existence of a URL alone.

## Historical simulation rule

A paper published in year `Y` is available from `Y + 1` by default.

Example:

    publication_year: 2018
    available_for_simulation_from: 2019

The retrieval layer must apply this rule before ranking documents.

## MethodMention

A method mention records how one method was used in one specific paper.

Example:

    name: 蒙特卡洛模拟
    role: uncertainty_analysis
    used_for: 分析随机故障下的调度策略稳定性
    confidence: 0.95

It does not contain general method guidance. General guidance belongs to a
future `MethodCard`.

## PaperMethodLink

`PaperMethodLink` supports the future many-to-many relationship:

    one paper -> many methods
    one method -> many papers

The relationship stores the method role, concrete use, evidence locations, and
confidence.

## Review lifecycle

Supported review states:

    draft -> reviewed -> published -> trusted
                                  \-> archived

State-transition enforcement will be implemented in the card service layer.

## Publication readiness

Draft cards may be incomplete.

`PaperCard.publication_issues()` reports missing minimum content such as:

- summary
- problem types
- model chain
- methods used
- validation
- reusable parts

This allows ingestion to create partial drafts while preventing silent
publication of low-quality cards.
