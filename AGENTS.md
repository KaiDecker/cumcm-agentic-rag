# 编码代理协作规则 / Coding Agent Collaboration Rules

<!-- lang: zh-CN -->


本文件规定所有编码代理在本仓库中的长期协作方式。开始设计或修改代码前必须先阅读；随时间变化的项目状态写入 `docs/PROJECT_HANDOFF.md`，不要写在这里。

### 用户环境与交付偏好

主要开发环境是 Windows、PowerShell、Git、Python 和 GitHub。命令应优先兼容 PowerShell。用户不能上传完整仓库压缩包，因此交付顺序是：可下载的 `git apply` 补丁、安全的 PowerShell 修改脚本、完整 PowerShell 命令、以及小文件的完整替换内容。脚本必须遇错停止、使用仓库相对路径、以 UTF-8 写入、不静默覆盖无关修改，并打印验证步骤。

### 缺失上下文的恢复

不要要求 ZIP。应请求最少且足够的 `Get-Content`、`Get-ChildItem`、`Select-String`、`git status`、`git log` 或 `git diff` 输出。也可以让用户运行 `scripts/export-agent-context.ps1`。

### 证据优先级

发生冲突时依次采用：当前检出的代码与测试、当前 Git 历史、当前仓库文档、较早的对话记录。不能虚构历史测试数量、私有语料状态或未完成的验收结果。

### 必需工作流

每个功能 PR 都必须包含实现、测试、功能文档、必要的 README 命令、handoff、roadmap、changelog、当前验证结果，以及相关架构和安全更新。自动测试只能使用合成夹具。代码与文档不同步时，里程碑不算完成。

### 双语文档规则

语言分区继续使用不可见的 HTML 语言标记；不要添加 `## 中文` 或 `## English` 包装标题，两部分之间使用独立的 `---` 分隔线。

所有面向人的仓库 Markdown 文档必须是**中文优先、英文完整对应**：中文部分位于英文部分之前，两种语言中的事实、命令、限制、测试数量和安全边界必须同步。技术标识符、代码、文件名、CLI 参数、JSON 字段和 Git 名称保持英文。新建或修改文档时必须同时更新两种语言。

### 私有数据与信任边界

公开补丁、测试和文档中不得出现私有 PDF、提取正文、私人标题与文件名、本地路径、精确哈希、评审备注、模型私有输出、`.env`、密钥或网关配置。模型输出只是候选证据。私有 PaperCard 草稿不得进入检索；发布必须满足显式策略和当前有效的人类批准；自动验证器目前不能授权发布。

### 验证与报告

在完整仓库中运行 `scripts/format.ps1`、`scripts/lint.ps1`、`scripts/test.ps1` 和 `git diff --check`。报告时要区分已通过、未运行、依赖本地环境以及涉及私有数据的手工验收，不能把局部测试说成完整测试。

### 命令与配置示例

以下代码块保持机器可执行形式，不翻译标识符：

```powershell
git apply --check .\change.patch
git apply .\change.patch
git diff --check
```

```powershell
Get-Content -Raw .\path\to\file
Get-Content .\path\to\large-file | Select-Object -Skip 100 -First 80
Get-ChildItem .\src, .\tests -Recurse -Filter *.py |
    Select-String -Pattern "search term"
git status --short
git branch --show-current
git log --oneline --decorate -n 30
git diff -- .\path\to\file
```

```powershell
$files = @(
    ".\src\path\one.py",
    ".\src\path\two.py",
    ".\tests\unit\test_example.py"
)
foreach ($file in $files) {
    "`n===== $file ====="
    Get-Content -Raw $file
}
```

```text
human
automated_verifier
human_override
```

```powershell
.\scripts\format.ps1
.\scripts\lint.ps1
.\scripts\test.ps1
git diff --check
```

---

<!-- lang: en -->


## Purpose

This file defines persistent collaboration rules for coding agents working on
this repository. Read it before proposing or applying changes. Current project
state belongs in `docs/PROJECT_HANDOFF.md`, not here.

## User environment and delivery preferences

The primary development environment is Windows, PowerShell, Git, Python, and
GitHub. Prefer PowerShell-compatible commands.

The user cannot upload a complete repository archive. Preferred delivery forms
are, in order:

1. a downloadable patch applied with `git apply`;
2. a downloadable PowerShell script that creates or updates files safely;
3. complete PowerShell commands;
4. complete replacement files for small changes.

For patches, include:

```powershell
git apply --check .\change.patch
git apply .\change.patch
git diff --check
```

PowerShell scripts should stop on errors, use repository-relative paths, write
UTF-8, avoid silently overwriting unrelated work, and print validation steps.

## Recovering missing repository context

Do not request a ZIP archive. Ask for the smallest useful command output.

```powershell
Get-Content -Raw .\path\to\file
Get-Content .\path\to\large-file | Select-Object -Skip 100 -First 80
Get-ChildItem .\src, .\tests -Recurse -Filter *.py |
    Select-String -Pattern "search term"
git status --short
git branch --show-current
git log --oneline --decorate -n 30
git diff -- .\path\to\file
```

For several small files:

```powershell
$files = @(
    ".\src\path\one.py",
    ".\src\path\two.py",
    ".\tests\unit\test_example.py"
)
foreach ($file in $files) {
    "`n===== $file ====="
    Get-Content -Raw $file
}
```

The user may also run `scripts/export-agent-context.ps1` and paste its output.

## Evidence precedence

When sources disagree, use this order:

1. current checked-out code and tests;
2. current Git history;
3. current repository documentation;
4. older conversation records.

State assumptions that cannot be verified. Never invent historical test counts,
private corpus state, or completed acceptance results.

## Required workflow

Before implementing a milestone:

1. read this file;
2. read `docs/PROJECT_HANDOFF.md`, `docs/roadmap.md`, and `CHANGELOG.md`;
3. inspect the relevant implementation and tests;
4. check the branch, HEAD, and working tree;
5. reconcile documentation claims with code;
6. use synthetic fixtures for automated tests.

Every functional PR must include implementation, tests, feature documentation,
README updates when commands change, handoff and roadmap updates, a changelog
entry, current validation results, and relevant architecture/security updates.
Code without synchronized documentation is not a complete milestone.

## Bilingual documentation policy

Language sections continue to use invisible HTML language markers. Do not add `## 中文` or `## English` wrapper headings; separate the two sections with a standalone `---` rule.

All human-facing repository Markdown must be complete, Chinese-first bilingual
content. The Chinese section precedes the English section, and both sections must
state the same facts, commands, limits, validation counts, and trust boundaries.
Technical identifiers, code, paths, CLI arguments, JSON fields, and Git names stay
in English. Every documentation change updates both languages in the same PR.

## Private-data boundary

Never place the following in public patches, tests, docs, or examples:

- private PDFs or extracted content;
- private titles, filenames, paths, exact hashes, or review notes;
- generated outputs derived from private papers;
- `.env`, API keys, gateway headers, or local Codex configuration;
- ignored private artifacts.

Use fictional identifiers and synthetic content. Automated tests must never
adjudicate, publish, or rewrite real private artifacts.

## Trust boundaries

Model output is candidate evidence, not trusted fact. Preserve source artifacts,
keep reviews append-only where practical, bind approvals to exact fingerprints,
and invalidate decisions when an artifact changes.

Private PaperCard drafts do not enter retrieval. Publication requires explicit
policy satisfaction and a currently valid approval. Decision sources must remain
distinguishable:

```text
human
automated_verifier
human_override
```

Until a later verified policy explicitly enables it, an automated verifier may
produce a report but may not authorize publication.

## Validation and reporting

Run the repository checks where available:

```powershell
.\scripts\format.ps1
.\scripts\lint.ps1
.\scripts\test.ps1
git diff --check
```

Clearly separate checks that passed, checks not run, checks requiring the user's
local environment, and manual acceptance involving private data. Never claim a
full suite passed when only a subset ran.
