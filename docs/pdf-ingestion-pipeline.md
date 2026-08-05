# PDF 摄取流水线 / PDF Ingestion Pipeline

<!-- lang: zh-CN -->
## 中文

### 目的与生命周期

PDF 摄取流水线把注册、提取和持久化组合成显式、可重复的过程：验证私有路径 → 注册来源 → 提取逐页文本 → 保存私有产物 → 生成结构化报告。它不自动发布 PaperCard。

### 幂等性与冲突

相同来源和相同字节可复用已有记录/产物；来源身份或哈希冲突必须明确失败，不能静默覆盖。单文档和清单批处理都应保留每项结果，某个文件失败不应掩盖其他文件的状态。

### 使用、批量报告与失败行为

PowerShell 支持单文件和 JSONL manifest。报告区分创建、复用、跳过和失败，并保留错误类型。路径越界、损坏 PDF、重复 ID、提取失败和写入失败都要安全停止或按项报告。

### 私有边界与真实 PDF 验收

PDF、注册记录和提取产物都在 `data/private/`。公开测试不包含真实论文。真实验收只记录匿名数量、状态和性能，不提交私人文件名、标题、哈希或正文。

### 后续阶段

摄取产物进入语料审计、确定性分段、视觉复核和 PaperCard 流程；任何模型输出都不能覆盖原始提取。

### 命令与配置示例

以下代码块保持机器可执行形式，不翻译标识符：

    validate manifest metadata
    -> register or reuse SourceDocument
    -> verify current source bytes
    -> transition status to extracting
    -> extract page-aware text
    -> atomically save the extraction artifact
    -> transition status to extracted
    -> return a typed result
    registered -> extracting -> extracted
                         \-> failed
    from pathlib import Path
    from cumcm_agent.ingestion import (
        DocumentImportRecord,
        PdfIngestionService,
    )
    private_root = Path("data/private")
    service = PdfIngestionService(private_root)
    record = DocumentImportRecord(
        publication_year=2018,
        contest_name="CUMCM",
        problem_code="A",
        paper_code="A440",
        title_hint="高温作业服设计",
        pdf_path="uploads/2018/A440.pdf",
    )
    result = service.ingest_pdf(record)
    result = service.ingest_pdf(record, retry_failed=True)
    result = service.ingest_pdf(
        record,
        overwrite_extraction=True,
        retry_failed=True,
    )
    {"publication_year":2018,"contest_name":"CUMCM","problem_code":"A","paper_code":"A440","pdf_path":"uploads/2018/A440.pdf","title_hint":"高温作业服设计"}
    {"publication_year":2018,"contest_name":"CUMCM","problem_code":"B","paper_code":"B225","pdf_path":"uploads/2018/B225.pdf","title_hint":"智能 RGV 的动态调度策略"}
    {"publication_year":2018,"contest_name":"CUMCM","problem_code":"C","paper_code":"C008","pdf_path":"uploads/2018/C008.pdf","title_hint":"基于 RFMT 模型的百货商场会员画像描绘"}
    report = service.ingest_manifest(
        private_root / "imports" / "2018.jsonl"
    )
    data/private/ingestion_reports/pdf/<run_id>.json
    data/private/
    ├── uploads/
    ├── imports/
    ├── registry/documents/
    ├── extracted_text/pdf/
    └── ingestion_reports/pdf/

---

<!-- lang: en -->
## English

## Purpose

The PDF ingestion pipeline turns the lower-level source registry and PDF
extractor into a repeatable business workflow.

For each PDF manifest item it coordinates:

    validate manifest metadata
    -> register or reuse SourceDocument
    -> verify current source bytes
    -> transition status to extracting
    -> extract page-aware text
    -> atomically save the extraction artifact
    -> transition status to extracted
    -> return a typed result

A JSONL manifest run isolates individual document failures and writes one
private batch report.

This layer does not run OCR, call an LLM, generate PaperCards, or publish
anything into a retrieval index.

## Lifecycle

The source-document lifecycle now includes:

    registered -> extracting -> extracted
                         \-> failed

An archived document cannot be reactivated by this pipeline.

A document in `failed` requires `retry_failed=True`, unless a matching
extraction artifact already exists and the service can safely repair an
interrupted status update.

## Idempotency

Re-running an unchanged manifest is safe.

The pipeline reuses an existing extraction only when all of the following are
true:

- the source document ID and stable manifest metadata match
- the source PDF still exists under `data/private/uploads/`
- the current PDF SHA-256 still matches the registry fingerprint
- the extraction artifact SHA-256 matches the registered PDF

A valid existing artifact produces the `reused` outcome and avoids parsing the
PDF again.

A stale extraction artifact is rejected unless `overwrite_extraction=True` is
provided. A source-file hash mismatch is always rejected and requires the
source to be reviewed and re-registered deliberately.

## Existing-document conflicts

The service will not silently change stable source identity metadata. An
existing document conflicts when a manifest changes one of:

- private PDF path
- publication year
- contest name
- problem code
- paper code

A title hint is descriptive rather than source identity and is not used for
this conflict check.

## Single-document usage

    from pathlib import Path

    from cumcm_agent.ingestion import (
        DocumentImportRecord,
        PdfIngestionService,
    )

    private_root = Path("data/private")
    service = PdfIngestionService(private_root)

    record = DocumentImportRecord(
        publication_year=2018,
        contest_name="CUMCM",
        problem_code="A",
        paper_code="A440",
        title_hint="高温作业服设计",
        pdf_path="uploads/2018/A440.pdf",
    )

    result = service.ingest_pdf(record)

For an intentional retry after a failed extraction:

    result = service.ingest_pdf(record, retry_failed=True)

For an intentional replacement of an existing extraction artifact:

    result = service.ingest_pdf(
        record,
        overwrite_extraction=True,
        retry_failed=True,
    )

## Manifest usage

Example `data/private/imports/2018.jsonl`:

    {"publication_year":2018,"contest_name":"CUMCM","problem_code":"A","paper_code":"A440","pdf_path":"uploads/2018/A440.pdf","title_hint":"高温作业服设计"}
    {"publication_year":2018,"contest_name":"CUMCM","problem_code":"B","paper_code":"B225","pdf_path":"uploads/2018/B225.pdf","title_hint":"智能 RGV 的动态调度策略"}
    {"publication_year":2018,"contest_name":"CUMCM","problem_code":"C","paper_code":"C008","pdf_path":"uploads/2018/C008.pdf","title_hint":"基于 RFMT 模型的百货商场会员画像描绘"}

Run it from Python:

    report = service.ingest_manifest(
        private_root / "imports" / "2018.jsonl"
    )

Each valid JSONL line is processed independently. A missing, changed, stale,
or unsupported item is reported as failed without preventing later lines from
running.

Manifest syntax and schema errors are different: they invalidate the manifest
before processing begins because line identity and ordering cannot be trusted.

## Batch reports

Reports are stored atomically under:

    data/private/ingestion_reports/pdf/<run_id>.json

A report contains:

- manifest path
- start and completion timestamps
- extracted, reused, and failed counts
- one typed result per manifest item
- evidence level, page count, character count, and warning count for successes
- bounded exception type and message for failures

Reports contain metadata only. Full page text remains in the extraction
artifact store.

## Failure behavior

Failures that occur after a document has been registered are recorded in the
registry as `failed` with a short exception-type warning. Detailed exception
messages belong to the private batch report.

Preflight conflicts such as archived documents are not mutated merely to make
the batch result say `failed`; the report preserves their actual registry
state.

## Private-data boundary

The workflow reads and writes only private runtime data:

    data/private/
    ├── uploads/
    ├── imports/
    ├── registry/documents/
    ├── extracted_text/pdf/
    └── ingestion_reports/pdf/

These files remain excluded from Git. The service does not copy, move, or
delete original PDFs.

## Real-PDF acceptance

Before this orchestration milestone, A440, B225, and C008 from the 2018
competition set were validated with the page-aware extractor. All pages had a
text layer, all three documents were graded `fulltext`, and no OCR was needed.

The pipeline implementation was also exercised against the same three source
types as one manifest run:

- first run: three extracted, zero failed
- second unchanged run: three reused, zero failed

## Next stage

The next recommended milestone is safe URL fetching and web-text extraction for
2025 sources. It should include request limits, redirect controls, content-type
checks, response-size limits, snapshot provenance, and prompt-injection-aware
handling of external text.
