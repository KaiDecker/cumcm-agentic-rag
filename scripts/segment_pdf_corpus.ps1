param(
    [string]$PrivateRoot = "data/private",
    [string[]]$DocumentId = @(),
    [int]$MaxChunkCharacters = 1800,
    [int]$MinChunkCharacters = 300,
    [int]$OverlapCharacters = 180,
    [switch]$ExcludeSparseTextPages,
    [switch]$UseApprovedVisualPromotions,
    [switch]$DryRun,
    [switch]$Overwrite
)

$ErrorActionPreference = "Stop"
$Arguments = @(
    "-m",
    "cumcm_agent.ingestion.paper_segmentation_cli",
    "--private-root",
    $PrivateRoot,
    "--max-chunk-characters",
    $MaxChunkCharacters,
    "--min-chunk-characters",
    $MinChunkCharacters,
    "--overlap-characters",
    $OverlapCharacters
)

foreach ($Id in $DocumentId) {
    $Arguments += @("--document-id", $Id)
}

if ($ExcludeSparseTextPages) {
    $Arguments += "--exclude-sparse-text-pages"
}

if ($UseApprovedVisualPromotions) {
    $Arguments += "--use-approved-visual-promotions"
}

if ($DryRun) {
    $Arguments += "--dry-run"
}

if ($Overwrite) {
    $Arguments += "--overwrite"
}

python @Arguments
if ($LASTEXITCODE -ne 0) {
    throw "PDF paper segmentation failed with exit code $LASTEXITCODE"
}
