param(
    [string]$PrivateRoot = "data/private",
    [int]$StartYear = 2018,
    [int]$EndYear = 2024,
    [string]$ContestName = "CUMCM",
    [string]$Output = "",
    [switch]$Overwrite
)

$ErrorActionPreference = "Stop"

$Arguments = @(
    "-m",
    "cumcm_agent.ingestion.manifest_generation_cli",
    "--private-root",
    $PrivateRoot,
    "--start-year",
    $StartYear,
    "--end-year",
    $EndYear,
    "--contest-name",
    $ContestName
)

if ($Output) {
    $Arguments += @("--output", $Output)
}

if ($Overwrite) {
    $Arguments += "--overwrite"
}

python @Arguments
if ($LASTEXITCODE -ne 0) {
    throw "PDF manifest generation failed with exit code $LASTEXITCODE"
}
