param(
    [string]$PrivateRoot = "data/private",
    [string[]]$QueueItemId = @(),
    [string[]]$DocumentId = @(),
    [ValidateRange(1, 100)]
    [int]$MaxPages = 25,
    [switch]$Execute,
    [switch]$Json
)

$ErrorActionPreference = "Stop"

$CommandArguments = @(
    "-m",
    "cumcm_agent.ingestion.visual_promotion_cli",
    "--private-root",
    $PrivateRoot,
    "--max-pages",
    $MaxPages
)

foreach ($Value in $QueueItemId) {
    $CommandArguments += @("--queue-item-id", $Value)
}
foreach ($Value in $DocumentId) {
    $CommandArguments += @("--document-id", $Value)
}
if ($Execute) {
    $CommandArguments += "--execute"
}
if ($Json) {
    $CommandArguments += "--json"
}

& python @CommandArguments
if ($LASTEXITCODE -ne 0) {
    throw "Approved visual promotion command failed with exit code $LASTEXITCODE."
}
