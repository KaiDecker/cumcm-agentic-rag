param(
    [string[]]$Files = @(),
    [ValidateRange(1, 200)]
    [int]$CommitCount = 30,
    [string]$OutputPath = ""
)

$ErrorActionPreference = "Stop"
$RepositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Push-Location $RepositoryRoot
try {
    $DefaultFiles = @(
        "AGENTS.md",
        "docs/PROJECT_HANDOFF.md",
        "docs/roadmap.md",
        "CHANGELOG.md"
    )
    $SelectedFiles = @($DefaultFiles + $Files | Select-Object -Unique)
    $Builder = [System.Text.StringBuilder]::new()

    function Add-Section {
        param([string]$Title, [string[]]$Lines)
        [void]$Builder.AppendLine("`n===== $Title =====")
        foreach ($Line in $Lines) {
            [void]$Builder.AppendLine($Line)
        }
    }

    Add-Section "repository" @(
        "root: $RepositoryRoot",
        "branch: $(git branch --show-current)",
        "head: $(git rev-parse HEAD)"
    )
    Add-Section "git status --short" @(git status --short)
    Add-Section "recent commits" @(git log --date=short --pretty=format:"%h %ad %s" -n $CommitCount)

    foreach ($File in $SelectedFiles) {
        if (Test-Path -LiteralPath $File -PathType Leaf) {
            Add-Section $File @(Get-Content -LiteralPath $File)
        }
        else {
            Add-Section $File @("[missing]")
        }
    }

    $Content = $Builder.ToString()
    if ([string]::IsNullOrWhiteSpace($OutputPath)) {
        $Content
    }
    else {
        $ResolvedOutput = Join-Path $RepositoryRoot $OutputPath
        $Parent = Split-Path -Parent $ResolvedOutput
        if (-not [string]::IsNullOrWhiteSpace($Parent)) {
            New-Item -ItemType Directory -Force -Path $Parent | Out-Null
        }
        [System.IO.File]::WriteAllText(
            $ResolvedOutput,
            $Content,
            [System.Text.UTF8Encoding]::new($false)
        )
        Write-Host "Agent context written to $ResolvedOutput"
    }
}
finally {
    Pop-Location
}
