param(
    [string]$PrivateRoot = "data/private",
    [Parameter(Mandatory = $true)]
    [string]$Manifest,
    [string]$RunId = "",
    [switch]$OverwriteExtraction,
    [switch]$RetryFailed
)

$ErrorActionPreference = "Stop"

$Arguments = @(
    "-m",
    "cumcm_agent.ingestion.pdf_pipeline_cli",
    "--private-root",
    $PrivateRoot,
    "--manifest",
    $Manifest
)

if ($RunId) {
    $Arguments += @("--run-id", $RunId)
}

if ($OverwriteExtraction) {
    $Arguments += "--overwrite-extraction"
}

if ($RetryFailed) {
    $Arguments += "--retry-failed"
}

python @Arguments
if ($LASTEXITCODE -ne 0) {
    throw "PDF manifest ingestion failed with exit code $LASTEXITCODE"
}
