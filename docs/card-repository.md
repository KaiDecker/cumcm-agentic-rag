# JSON PaperCard 仓库 / JSON PaperCard Repository

<!-- lang: zh-CN -->
## 中文

### 目的与布局

JSON 仓库是经过验证的 PaperCard 的本地持久化层，简单、可检查，并可在未来替换为数据库。标准路径位于 `data/cards/papers/competition/<year>/` 或 `academic/<year>/`；只加载 `papers/` 下文件。

### 操作与原子写入

仓库提供显式 overwrite 的 `save()`、按 ID 的 `get()`、稳定排序的 `list_cards()`、`CardQuery` 过滤、删除、计数和重复候选报告。每次读取都通过 Pydantic 验证；损坏 JSON、文件名/ID 不一致和持久化重复 ID 会报错。写入先落到同目录临时文件，再 `os.replace()`。

### 过滤与历史规则

支持论文类型、复核状态、证据等级、年份范围、历史模拟年份、竞赛和题号过滤。历史可用性在未来排名之前处理。

### 重复检测与错误

重复信号包括 ID、DOI、URL、PDF SHA-256、标准化标题+年份和竞赛元数据。仓库不会自动合并，而是返回证据供人或服务层决定。主要异常为 `CardRepositoryError`、`CardNotFoundError`、`CardAlreadyExistsError` 和 `CardDataError`。

### 限制

当前不提供数据库事务、并发写锁、自动重复合并或通用 schema 迁移。全文/向量排名属于检索层；发布生命周期由服务层执行。

### 命令与配置示例

以下代码块保持机器可执行形式，不翻译标识符：

    data/cards/
    └── papers/
        ├── competition/
        │   └── 2018/
        │       └── paper_2018_b217.json
        └── academic/
            └── 2024/
                └── paper_example_academic.json
    publication_year: 2018
    available_for_simulation_from: 2019

---

<!-- lang: en -->
## English

## Purpose

The JSON repository is the local-development persistence layer for validated
`PaperCard` objects. It is intentionally simple, inspectable, and replaceable by
a future PostgreSQL implementation.

The repository does not perform retrieval ranking or LLM generation. Its job is
to store, validate, filter, and audit paper-card records reliably.

## Storage layout

A repository rooted at `data/cards` uses the following canonical paths:

    data/cards/
    └── papers/
        ├── competition/
        │   └── 2018/
        │       └── paper_2018_b217.json
        └── academic/
            └── 2024/
                └── paper_example_academic.json

Only files below `papers/` are loaded by `JsonPaperCardRepository`. This leaves
room for future method-card storage without confusing the paper repository.

## Core operations

`JsonPaperCardRepository` provides:

- atomic `save()` with explicit overwrite control;
- `get()` by `card_id`;
- stable `list_cards()` ordering;
- structured `CardQuery` filtering;
- `delete()`;
- `count()`;
- duplicate-candidate reporting.

Every JSON document is validated through `PaperCard` when loaded. Malformed
JSON, filename/card-ID mismatches, and duplicate persisted card IDs raise
`CardDataError` instead of being silently ignored.

## Atomic writes

A save is written to a temporary file in the destination directory, flushed to
disk, and moved into place with `os.replace()`.

This prevents a partially written JSON document from replacing a valid card if
the process fails during serialization or writing. Temporary files are removed
in a `finally` block.

## Query filters

`CardQuery` supports filtering by:

- paper kind;
- review status;
- evidence level;
- publication-year range;
- historical simulation year;
- competition name;
- competition problem code;
- archived-card inclusion.

Historical filtering uses `PaperCard.is_available_for_simulation()` and is
therefore applied before future retrieval ranking.

For a paper published in 2018:

    publication_year: 2018
    available_for_simulation_from: 2019

A query with `simulation_year=2018` must reject that card, while a query with
`simulation_year=2019` may return it.

## Duplicate detection

Duplicate detection is conservative and returns evidence for human or service
layer decisions. It does not automatically merge cards.

Signals include:

- card ID;
- normalized DOI;
- normalized source URL;
- PDF SHA-256 hash;
- normalized title plus publication year;
- competition name, year, problem code, and paper code.

A `DuplicateReport` groups all matching reasons by existing card ID.

The repository itself prevents accidental overwrite of the same `card_id`.
Other duplicate signals are reported so that the future ingestion service can
ask for human confirmation.

## Error model

Repository-specific exceptions are:

- `CardRepositoryError`;
- `CardNotFoundError`;
- `CardAlreadyExistsError`;
- `CardDataError`.

These exceptions will later be translated into API responses by the service and
FastAPI layers.

## Deliberate limitations

This implementation does not yet include:

- database transactions;
- concurrent writer locking;
- full-text or vector indexing;
- draft-to-published lifecycle enforcement;
- automatic duplicate merging;
- card schema migrations.

Those responsibilities belong to later storage, service, ingestion, and
retrieval milestones.
