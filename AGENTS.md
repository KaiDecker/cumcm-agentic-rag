# AGENTS.md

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
