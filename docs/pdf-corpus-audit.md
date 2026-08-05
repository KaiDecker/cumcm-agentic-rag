# PDF 语料审计 / PDF Corpus Audit

<!-- lang: zh-CN -->
## 中文

### 目的与就绪状态

语料审计汇总已摄取 PDF 的页状态、可提取比例、替换字符、空白页、图像页和错误，形成 ready/review/blocked 等文档级判断。它不修复源文件，也不自动调用 OCR 或模型。

### 运行方式

通过 PowerShell 对整个私有提取目录或指定文档运行，输出私有机器可读报告和匿名控制台汇总。审计应确定性排序，并可重复运行。

### 推荐流程

先摄取，再审计；ready 文档进入分段，review 文档生成视觉复核队列，blocked 文档先处理来源/解析问题。旧的汇总数字只是历史记录，实时状态必须从本地被忽略产物读取。

### 命令与配置示例

以下代码块保持机器可执行形式，不翻译标识符：

```powershell
.\scripts\audit_pdf_corpus.ps1 `
  -PrivateRoot "data/private" `
  -RunId "pdf_audit_2016_2024" `
  -StartYear 2016 `
  -EndYear 2024
```

```text
data/private/corpus_audits/pdf/<run_id>.json
data/private/corpus_audits/pdf/<run_id>.csv
```

---

<!-- lang: en -->
## English

The first supported private corpus covers text-extractable competition papers
from 2016 through 2024. Web pages, image-only publications, and OCR conversion
are outside the initial Agentic RAG ingestion scope.

The corpus audit inspects three independent layers without modifying them:

1. PDF files physically present beneath `data/private/uploads/`.
2. uploaded-PDF records in the private document registry.
3. page-aware extraction artifacts beneath `data/private/extracted_text/pdf/`.

It detects:

- uploaded PDFs that have not been registered;
- registry records whose source file is missing;
- current source hashes or sizes that no longer match registration;
- missing, corrupted, or stale extraction artifacts;
- partial, image-only, metadata-only, sparse, empty, or failed pages;
- extraction warnings;
- duplicate PDF bytes stored at multiple private paths;
- registered papers outside the configured target year range;
- year, problem-code, evidence-level, issue, and readiness totals.

## Readiness

Each registered PDF is classified as:

- `ready`: source identity is intact and the extraction is warning-free full text;
- `review`: extraction is usable but has quality warnings or duplicate content;
- `blocked`: source identity, extraction identity, extraction availability, or
  target-year requirements are not satisfied.

`ready` means suitable for the next PaperCard draft stage. It does not mean the
paper has been human-reviewed or published into retrieval.

## Running an audit

From an activated project virtual environment:

```powershell
.\scripts\audit_pdf_corpus.ps1 `
  -PrivateRoot "data/private" `
  -RunId "pdf_audit_2016_2024" `
  -StartYear 2016 `
  -EndYear 2024
```

Omit `-RunId` to generate a unique identifier. Use `-Overwrite` only when
intentionally replacing a report with the same run ID.

Outputs are private and ignored by Git:

```text
data/private/corpus_audits/pdf/<run_id>.json
data/private/corpus_audits/pdf/<run_id>.csv
```

The JSON file is the validated machine-readable artifact. The CSV file is a
UTF-8-with-BOM review table intended for spreadsheet inspection on Windows.
It includes registered documents and separate rows for unregistered PDFs.

## Recommended workflow

1. Copy the 2016–2024 PDFs beneath `data/private/uploads/<year>/`.
2. Prepare and ingest JSONL manifests with the existing PDF pipeline.
3. Run the corpus audit.
4. Resolve all `blocked` rows.
5. Inspect and accept or repair all `review` rows.
6. Begin PaperCard draft generation only from the accepted `ready` set.

The audit never deletes PDFs, changes registry records, overwrites extraction
artifacts, performs OCR, or calls an LLM.
