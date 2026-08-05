# PDF 语料清单工作流 / PDF Corpus Manifest Workflow

<!-- lang: zh-CN -->
## 中文

### 私有布局与校验

语料清单描述 `data/private/uploads/<year>/` 等受控位置中的 PDF。生成器检查年份、竞赛/题号/论文代码、相对路径、文件存在性、重复 ID 和重复来源；清单本身是 UTF-8 JSONL。

### 生成与摄取

PowerShell 可为 2018–2024 等范围生成清单，再交给 PDF 摄取流水线。默认先预览，显式执行后才写入/摄取。命令中的路径和标识符必须与本地私有布局一致。

### 安全迁移

移动已接受 PDF 时先规划目标位置、验证不覆盖、更新清单/注册信息，再重新审计。不要用脚本静默移动不相关文件，也不要在 Git 中记录私人文件名和哈希。

### 后续工作流

清单摄取后依次运行语料审计、分段、视觉队列、人工裁决、页面晋升和 PaperCard 阶段。

### 命令与配置示例

以下代码块保持机器可执行形式，不翻译标识符：

```text
data/private/uploads/<year>/<problem>/(<paper_code>)<title>.pdf
```

```text
data/private/uploads/2018/A/(A440)高温作业服设计.pdf
data/private/uploads/2021/D/(D029)确定汽车装配顺序问题的算法.pdf
```

```powershell
.\scripts\generate_pdf_manifest.ps1 `
  -PrivateRoot "data/private" `
  -StartYear 2018 `
  -EndYear 2024
```

```text
data/private/manifests/pdf-corpus-2018-2024.jsonl
```

```json
{"publication_year":2021,"contest_name":"CUMCM","problem_code":"D","paper_code":"D029","title_hint":"确定汽车装配顺序问题的算法","pdf_path":"uploads/2021/D/(D029)确定汽车装配顺序问题的算法.pdf"}
```

```powershell
.\scripts\ingest_pdf_manifest.ps1 `
  -PrivateRoot "data/private" `
  -Manifest "manifests/pdf-corpus-2018-2024.jsonl" `
  -RunId "pdf_run_2018_2024_initial"
```

```text
data/private/registry/documents/<document_id>.json
data/private/extracted_text/pdf/<document_id>.json
data/private/ingestion_reports/pdf/<run_id>.json
```

```text
uploads/2018/A440.pdf
```

```text
uploads/2018/A/(A440)高温作业服设计.pdf
```

```powershell
.\scripts\audit_pdf_corpus.ps1 `
  -PrivateRoot "data/private" `
  -RunId "pdf_audit_2018_2024" `
  -StartYear 2018 `
  -EndYear 2024

.\scripts\segment_pdf_corpus.ps1 `
  -PrivateRoot "data/private"
```

---

<!-- lang: en -->
## English

This workflow converts convention-based private uploads into a validated JSONL
manifest and then runs the existing PDF ingestion pipeline.

## Supported private layout

The generator expects exactly:

```text
data/private/uploads/<year>/<problem>/(<paper_code>)<title>.pdf
```

Examples:

```text
data/private/uploads/2018/A/(A440)高温作业服设计.pdf
data/private/uploads/2021/D/(D029)确定汽车装配顺序问题的算法.pdf
```

Both ASCII and full-width Chinese parentheses are accepted. The complete title
after the paper code is preserved as `title_hint`; source files are never
renamed, moved, or copied by the generator.

The generator derives:

- `publication_year` from the year directory
- `problem_code` from the problem directory
- `paper_code` from the filename prefix
- `title_hint` from the remaining filename text
- `pdf_path` as a portable path relative to `data/private`
- `document_id` through the existing deterministic year-and-paper-code rule

## Validation

Manifest generation stops without writing output when it finds:

- an unexpected directory depth
- a non-four-digit year directory
- a problem directory that is not one ASCII letter
- a filename that does not match `(<paper_code>)<title>.pdf`
- a mismatch between the problem directory and paper-code prefix
- multiple files resolving to the same document ID
- identical PDF bytes stored under multiple corpus identities

Files whose leading year is outside the requested range are counted and
skipped. Output records are sorted deterministically by year, problem, natural
paper-code order, and path.

## Generate the 2018-2024 manifest

From the repository root:

```powershell
.\scripts\generate_pdf_manifest.ps1 `
  -PrivateRoot "data/private" `
  -StartYear 2018 `
  -EndYear 2024
```

The default output is:

```text
data/private/manifests/pdf-corpus-2018-2024.jsonl
```

Generation refuses to replace an existing manifest unless `-Overwrite` is
supplied.

Each JSONL line has the existing `DocumentImportRecord` shape, for example:

```json
{"publication_year":2021,"contest_name":"CUMCM","problem_code":"D","paper_code":"D029","title_hint":"确定汽车装配顺序问题的算法","pdf_path":"uploads/2021/D/(D029)确定汽车装配顺序问题的算法.pdf"}
```

## Ingest the generated manifest

```powershell
.\scripts\ingest_pdf_manifest.ps1 `
  -PrivateRoot "data/private" `
  -Manifest "manifests/pdf-corpus-2018-2024.jsonl" `
  -RunId "pdf_run_2018_2024_initial"
```

The wrapper uses the existing `PdfIngestionService`. Each item is isolated in
the batch report, and the command returns nonzero when any item fails.

Successful processing produces or reuses:

```text
data/private/registry/documents/<document_id>.json
data/private/extracted_text/pdf/<document_id>.json
data/private/ingestion_reports/pdf/<run_id>.json
```

## Safe relocation of previously accepted PDFs

Earlier acceptance files may already be registered under paths such as:

```text
uploads/2018/A440.pdf
```

After reorganizing the corpus, the generated manifest may reference:

```text
uploads/2018/A/(A440)高温作业服设计.pdf
```

When the document identity metadata still matches, the ingestion pipeline
computes the current file SHA-256. It updates the registered path and filename
only when the new file bytes match the previously registered SHA-256 exactly.
The existing extraction artifact is then reused. Changed bytes remain a hard
conflict and are never silently accepted as a relocation.

## Continue the corpus workflow

After ingestion succeeds:

```powershell
.\scripts\audit_pdf_corpus.ps1 `
  -PrivateRoot "data/private" `
  -RunId "pdf_audit_2018_2024" `
  -StartYear 2018 `
  -EndYear 2024

.\scripts\segment_pdf_corpus.ps1 `
  -PrivateRoot "data/private"
```

All manifests, registry records, extraction artifacts, reports, and
segmentation artifacts remain below the ignored private data root.
