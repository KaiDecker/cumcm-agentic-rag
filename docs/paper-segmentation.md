# 论文结构分段 / Paper Structure Segmentation

<!-- lang: zh-CN -->
## 中文

### 输入、输出与分类

结构分段读取逐页提取结果，按标题、编号和版式线索确定性识别论文部分，生成带页码和源锚点的 chunk。标准分类包括摘要、问题重述/分析、假设、符号、模型、求解、验证、优缺点、参考文献和附录等。

### 清理与切块

只做可解释的空白、换行和字符清理，不改写公式或语义。超长部分按稳定规则切块，保留文档 ID、页范围、章节、顺序和来源提取哈希。

### 运行与验收

PowerShell 支持预览、单文档、批量和显式覆盖。产物位于 private root。验收关注确定性、页码覆盖、章节顺序、重复运行复用和错误文档隔离。

### 限制

该阶段不是语义摘要器，不自动修复坏 OCR，不判断方法正确性。视觉晋升后的内容必须通过后续感知晋升结果的重新分段显式重建。

### 命令与配置示例

以下代码块保持机器可执行形式，不翻译标识符：

```text
data/private/extracted_text/pdf/<document_id>.json
```

```text
data/private/segmented_text/pdf/<document_id>.json
```

```text
maximum chunk size: 1800 characters
minimum preferred size: 300 characters
overlap target: 180 characters
```

```text
chunk_id
document_id
section_id
section_type
section_title
page_start
page_end
page_numbers
fragments[]
text
character_count
content_sha256
warnings[]
```

```powershell
.\scripts\segment_pdf_corpus.ps1 `
  -PrivateRoot "data/private"
```

```powershell
.\scripts\segment_pdf_corpus.ps1 `
  -DocumentId "document_2018_a440", "document_2018_b225"
```

```powershell
.\scripts\segment_pdf_corpus.ps1 `
  -MaxChunkCharacters 1600 `
  -MinChunkCharacters 250 `
  -OverlapCharacters 160
```

---

<!-- lang: en -->
## English

The PDF extractor preserves text page by page. The segmentation stage converts
those page artifacts into structural sections and retrieval-ready evidence
chunks without calling an LLM.

This stage exists so later PaperCard generation, BM25 retrieval, embeddings,
and agent reasoning all consume the same stable evidence units.

## Input and output

Input:

```text
data/private/extracted_text/pdf/<document_id>.json
```

Output:

```text
data/private/segmented_text/pdf/<document_id>.json
```

Both locations are private and ignored by Git.

Each output artifact contains:

- the source PDF and extraction hashes;
- the segmentation policy;
- detected structural sections;
- canonical section categories;
- page-aware evidence chunks;
- per-page text fragments inside each chunk;
- deterministic section and chunk IDs;
- chunk SHA-256 digests;
- cleanup and fallback warnings;
- aggregate segmentation metrics.

## Canonical section categories

The deterministic classifier recognizes common mathematical-modeling paper
sections such as:

- title, abstract, and keywords;
- problem restatement and problem analysis;
- assumptions and symbol definitions;
- data preprocessing;
- model establishment and model solution;
- results analysis, validation, and sensitivity analysis;
- model evaluation and conclusions;
- references and appendices.

The original heading text is always retained. A child heading that has no
specific category may inherit the nearest recognized parent category. Content
that cannot be classified is retained as `other`; it is never discarded merely
because the heading rules are uncertain.

## Cleanup behavior

Before section detection, the segmenter:

- normalizes whitespace and line endings;
- removes standalone page-number lines;
- detects exact repeated header or footer lines across pages;
- joins visually wrapped lines into readable paragraphs;
- preserves page boundaries through page-scoped fragments.

The cleanup is intentionally conservative. It does not attempt to reconstruct
formula layout, tables, figures, or multi-column geometry from the PDF. The
original page number remains available for human verification.

## Chunking behavior

The default policy uses:

```text
maximum chunk size: 1800 characters
minimum preferred size: 300 characters
overlap target: 180 characters
```

Chunks are formed inside structural sections. They do not cross section
boundaries. Long paragraphs are split on sentence punctuation where possible,
and then by a hard character boundary only when necessary.

Overlap repeats trailing text units from the previous chunk when the section is
long enough. The `overlap_from_previous` field and a warning make duplication
explicit.

Every chunk stores:

```text
chunk_id
document_id
section_id
section_type
section_title
page_start
page_end
page_numbers
fragments[]
text
character_count
content_sha256
warnings[]
```

`fragments[]` is the authoritative page mapping. A chunk spanning pages 8 and 9
contains separate fragments for those pages rather than losing provenance in a
single untraceable string.

## Running segmentation

From an activated Windows virtual environment:

```powershell
.\scripts\segment_pdf_corpus.ps1 `
  -PrivateRoot "data/private"
```

Segment selected documents:

```powershell
.\scripts\segment_pdf_corpus.ps1 `
  -DocumentId "document_2018_a440", "document_2018_b225"
```

Override chunk thresholds:

```powershell
.\scripts\segment_pdf_corpus.ps1 `
  -MaxChunkCharacters 1600 `
  -MinChunkCharacters 250 `
  -OverlapCharacters 160
```

An unchanged artifact with the same source-extraction hash and policy is reused.
Use `-Overwrite` only when intentionally replacing a stale artifact or changing
the policy.

## Acceptance results

The deterministic segmenter was exercised against the three existing private
2018 acceptance papers with the default policy:

| Document | Pages | Sections | Chunks |
|---|---:|---:|---:|
| `document_2018_a440` | 31 | 60 | 65 |
| `document_2018_b225` | 99 | 55 | 98 |
| `document_2018_c008` | 27 | 43 | 50 |

These counts are diagnostics, not quality targets. Different papers naturally
have different heading depth and section length.

## Deliberate limitations

This stage does not:

- call an LLM;
- summarize or reinterpret the source;
- repair equations or tables;
- infer missing page content;
- publish PaperCards;
- build a retrieval index;
- modify source PDFs or extraction artifacts.

Heading recognition is heuristic. Later PaperCard generation must cite chunk
IDs and page numbers, and human review must remain able to inspect the original
PDF whenever extracted text is ambiguous.
