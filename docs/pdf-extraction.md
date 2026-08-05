# PDF 文本提取 / PDF Text Extraction

<!-- lang: zh-CN -->
## 中文

### 目的与输入边界

PDF 提取层只接受已注册且位于 private root 内的 PDF。它读取源文件、逐页提取文本并记录解析器与源哈希，不生成 PaperCard、不调用模型、不把结果发布到检索。

### 解析与页面状态

实现使用 PyMuPDF/PyPDF 等受控解析器，输出页码、文本、字符统计和诊断。页面被标记为 ready、partial、image-only、empty 或 error 等状态，以区分正常文本、可疑缺失和需要视觉/OCR 复核的页面。

### 证据等级与 OCR 策略

文档级证据等级根据真实可用内容产生，不能因为文件存在就假定 fulltext。初始 OCR 策略是明确标记而非静默自动 OCR；可疑页面进入视觉复核队列，原始 PDF 始终保留最高权威。

### 私有产物、安全与依赖

提取 JSON 位于 `data/private/` 并记录源路径、哈希、解析器和时间。不得执行 PDF 内内容；路径必须受限；错误要结构化报告。自动测试使用合成 PDF，后续阶段在此产物上做审计、分段和视觉处理。

### 命令与配置示例

以下代码块保持机器可执行形式，不翻译标识符：

    data/private/extracted_text/pdf/<document_id>.json
    from pathlib import Path
    from cumcm_agent.ingestion.extraction_store import JsonPdfExtractionStore
    from cumcm_agent.ingestion.pdf_extraction import PdfTextExtractor
    from cumcm_agent.ingestion.registry import JsonDocumentRegistry
    private_root = Path("data/private")
    registry = JsonDocumentRegistry(private_root)
    extractor = PdfTextExtractor(private_root)
    store = JsonPdfExtractionStore(private_root)
    document = registry.get("document_2018_b217")
    result = extractor.extract(document)
    store.save(result)
    pypdf>=5.9,<7
    python -m pip install -e ".[dev]"

---

<!-- lang: en -->
## English

## Purpose

This layer converts a registered private PDF into a page-aware extraction
artifact. It preserves provenance and diagnostics so later card generation can
cite pages and distinguish full text from incomplete or image-only evidence.

It does not perform OCR, call an LLM, generate a PaperCard, or publish anything
to the RAG index.

## Input boundary

The extractor accepts a `SourceDocument` produced by the document registry.

The source must:

- have source type `uploaded_pdf`
- point to a file under `data/private/uploads/`
- contain the SHA-256 recorded at registration time
- still match that SHA-256 when extraction begins

A hash mismatch raises `SourceFileChangedError`. This prevents extraction from
silently using a file that changed after registration.

## Parser

The first implementation uses `pypdf`.

The extraction artifact records:

- parser name
- parser version
- source file SHA-256
- extraction timestamp
- extraction policy thresholds
- page-level text and diagnostics
- aggregate quality metrics
- evidence level
- warnings

Parser provenance is persisted because extraction behavior can change between
library versions.

Some malformed PDFs cause parsers to return isolated Unicode surrogate code
points that cannot be represented in JSON. The extractor replaces only those
invalid code points with the Unicode replacement marker (`U+FFFD`) before
schema validation. Page-level and document-level warnings preserve the fact
that replacement occurred; surrounding text, page provenance, and source
hashes remain unchanged.

## Page statuses

Each page receives exactly one status:

- `text`: enough extractable text for the configured page threshold
- `sparse_text`: some text, but below the page threshold
- `image_only`: no text and at least one detectable image
- `empty`: no text and no detectable image
- `error`: page-level extraction failed

A page failure is isolated where possible. Other pages remain available, and
the document receives a warning and a lower evidence grade.

## Evidence grading

The extraction result maps to the existing card evidence levels:

- `fulltext`
- `partial_text`
- `image_only`
- `metadata_only`

`fulltext` requires:

- readable-page coverage at or above the configured threshold
- total extracted characters at or above the configured threshold
- no page extraction errors

Any PDF with some text but insufficient coverage or volume becomes
`partial_text`.

A PDF with no text and detectable page images becomes `image_only`.

A PDF with neither extractable text nor detectable images becomes
`metadata_only`. This is a conservative result, not proof that the source has
no meaningful content.

## OCR policy

OCR is intentionally excluded from this milestone.

Image-only and mixed PDFs are identified and retained with warnings. A later
OCR stage can consume those artifacts without changing the plain-text parser
or silently upgrading evidence quality.

## Private artifact storage

`JsonPdfExtractionStore` writes artifacts under:

    data/private/extracted_text/pdf/<document_id>.json

Writes use a temporary file in the same directory followed by `os.replace`.

The store supports:

- save
- explicit overwrite
- get
- list
- exists
- delete

Deleting an extraction artifact never deletes the source PDF.

## Example

    from pathlib import Path

    from cumcm_agent.ingestion.extraction_store import JsonPdfExtractionStore
    from cumcm_agent.ingestion.pdf_extraction import PdfTextExtractor
    from cumcm_agent.ingestion.registry import JsonDocumentRegistry

    private_root = Path("data/private")
    registry = JsonDocumentRegistry(private_root)
    extractor = PdfTextExtractor(private_root)
    store = JsonPdfExtractionStore(private_root)

    document = registry.get("document_2018_b217")
    result = extractor.extract(document)
    store.save(result)

## Security and trust

PDF content is untrusted input.

This implementation:

- never executes embedded PDF content
- does not follow links found inside PDFs
- does not write outside the configured private extraction directory
- rechecks the registered file hash
- rejects password-protected PDFs that cannot be opened without a password
- records page-level parser failures instead of treating them as valid text

Resource limits and subprocess isolation are later hardening tasks. Large or
malicious PDFs should not be exposed directly through a public upload endpoint
until those controls exist.

## Dependency

Runtime dependency:

    pypdf>=5.9,<7

After applying the patch, refresh the environment:

    python -m pip install -e ".[dev]"

## Next stage

After validating this extractor on a small PDF acceptance set, the next
milestone should add either:

1. a PDF extraction orchestration service that updates document lifecycle
   state and supports batch execution; or
2. safe URL fetching and web-text extraction for the 2025 sources.

The recommended order is to run a real-PDF acceptance pass first, then add the
orchestration service before batch-importing all historical papers.
