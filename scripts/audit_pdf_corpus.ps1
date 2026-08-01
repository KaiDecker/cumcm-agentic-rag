param(
    [string]$PrivateRoot = "data/private",
    [string]$RunId = "",
    [int]$StartYear = 2016,
    [int]$EndYear = 2024,
    [switch]$Overwrite
)

$ErrorActionPreference = "Stop"

$Arguments = @(
    "-m",
    "cumcm_agent.ingestion.corpus_audit_cli",
    "--private-root",
    $PrivateRoot,
    "--start-year",
    $StartYear,
    "--end-year",
    $EndYear
)

if ($RunId) {
    $Arguments += @("--run-id", $RunId)
}

if ($Overwrite) {
    $Arguments += "--overwrite"
}

python @Arguments
if ($LASTEXITCODE -ne 0) {
    throw "PDF corpus audit failed with exit code $LASTEXITCODE"
}
