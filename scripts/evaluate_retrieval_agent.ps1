param(
    [string]$Dataset = "evaluation/benchmarks/synthetic-v1.json",
    [string]$OutputPath = "",
    [switch]$Json,
    [switch]$AllowRegression
)

$ErrorActionPreference = "Stop"

$CommandArguments = @(
    "-m",
    "cumcm_agent.evaluation.cli",
    "--dataset",
    $Dataset
)

if (-not [string]::IsNullOrWhiteSpace($OutputPath)) {
    $CommandArguments += @("--output", $OutputPath)
}
if ($Json) {
    $CommandArguments += "--json"
}
if ($AllowRegression) {
    $CommandArguments += "--allow-regression"
}

& python @CommandArguments
if ($LASTEXITCODE -ne 0) {
    throw "Retrieval and Agent evaluation failed with exit code $LASTEXITCODE."
}
