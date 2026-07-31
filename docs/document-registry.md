# Source Document Registry

## Purpose

The document registry is the boundary between private source material and the
later extraction and card-generation pipeline.

It records where a PDF or URL came from, assigns a stable document identifier,
normalizes source metadata, detects duplicates, and persists a small JSON
record. It does not extract PDF text, fetch web content, or call an LLM.

## Private-data boundary

Original PDFs and runtime registry files belong under:

    data/private/
    ├── uploads/
    │   ├── 2016/
    │   ├── ...
    │   └── 2024/
    ├── imports/
    └── registry/
        └── documents/

These files must remain excluded from Git.

Published PaperCard JSON files remain under `data/cards/` and are managed by
the card repository.

## SourceDocument

`SourceDocument` supports two source types:

- `uploaded_pdf`
- `web_page`

Common metadata includes:

- stable `document_id`
- publication year
- optional contest, problem, and paper codes
- optional title hint
- ingestion status
- timezone-aware registration timestamps
- warnings

PDF records additionally contain:

- original filename
- path relative to `data/private`
- SHA-256 digest
- file size
- media type

Web records contain a normalized HTTP or HTTPS URL.

## Path safety

PDF registration accepts only files that resolve inside the configured private
root and specifically under its `uploads/` directory.

Persisted paths are portable POSIX-style relative paths such as:

    uploads/2018/B217.pdf

Absolute paths, drive-qualified paths, parent traversal, and files outside the
private root are rejected.

Deleting a registry record never deletes the original PDF.

## URL normalization

URLs are normalized before duplicate comparison:

- scheme and hostname are lowercased
- default ports are removed
- fragments are removed
- query parameters are sorted
- a non-root trailing slash is removed
- embedded credentials are rejected

Registration does not fetch or trust the URL content.

## Duplicate detection

The registry checks stable source identifiers:

- document ID
- PDF SHA-256
- normalized source URL
- normalized private path

A duplicate raises `DuplicateDocumentError` and reports the matching document
and fields.

Competition-paper title and semantic duplicate checks remain in the PaperCard
repository because they require card-level metadata rather than source-file
identity.

## Atomic persistence

Each source record is stored as one UTF-8 JSON file:

    data/private/registry/documents/document_2018_b217.json

Writes use a temporary file in the same directory followed by `os.replace`.
This reduces the risk of a partially written registry record.

## JSONL import manifest

Bulk source metadata can be prepared as UTF-8 JSONL.

PDF example:

    {"publication_year":2018,"contest_name":"CUMCM","problem_code":"B","paper_code":"B217","pdf_path":"uploads/2018/B217.pdf"}

URL example:

    {"document_id":"document_2025_a001","publication_year":2025,"contest_name":"CUMCM","problem_code":"A","paper_code":"A001","source_url":"https://example.com/2025/A001"}

Each record must contain exactly one of:

- `pdf_path`
- `source_url`

When `document_id` is omitted, competition records derive it from year and
paper code:

    document_<year>_<paper_code_lowercase>

The manifest loader reports invalid line numbers and rejects duplicate resolved
document IDs. Manifest writing is also atomic.

## Current non-goals

This layer intentionally does not:

- copy or move uploaded PDFs
- parse PDF text or images
- fetch web pages
- execute content from external sources
- generate PaperCards
- publish cards into the RAG index
- provide multi-file transactional batch registration

Those responsibilities belong to later ingestion services.

## Next stage

The next ingestion milestone should add PDF text extraction with:

- page-aware text output
- extraction diagnostics
- image-only and partial-text detection
- parser provenance
- safe failure handling
- no automatic card publication
