param(
    [string]$PrivateRoot = "data/private",
    [string[]]$DocumentId = @(),
    [switch]$ExcludeEmptyPages
)

$ErrorActionPreference = "Stop"

$Arguments = @(
    "-m",
    "cumcm_agent.ingestion.visual_review_cli",
    "--private-root",
    $PrivateRoot
)

foreach ($Id in $DocumentId) {
    $Arguments += @("--document-id", $Id)
}

if ($ExcludeEmptyPages) {
    $Arguments += "--exclude-empty-pages"
}

python @Arguments
if ($LASTEXITCODE -ne 0) {
    throw "PDF visual-review queue generation failed with exit code $LASTEXITCODE"
}
