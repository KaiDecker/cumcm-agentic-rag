# Card Domain Model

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
