# JSON Paper Card Repository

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
