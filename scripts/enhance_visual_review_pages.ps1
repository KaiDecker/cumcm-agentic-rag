param(
    [ValidateSet("qwen", "openai")]
    [string]$Provider = "qwen",
    [string]$PrivateRoot = "data/private",
    [string[]]$DocumentId = @(),
    [string[]]$QueueItemId = @(),
    [ValidateRange(1, 25)]
    [int]$MaxPages = 5,
    [ValidateSet("low", "high", "original", "auto")]
    [string]$Detail = "high",
    [ValidateRange(72, 300)]
    [int]$Dpi = 144,
    [ValidateRange(1, 131072)]
    [int]$MaxOutputTokens = 8192,
    [string]$Model = "",
    [string]$BaseUrl = "",
    [string]$ApiKeyEnv = "",
    [switch]$RetryFailed,
    [switch]$Overwrite,
    [switch]$Execute
)

$ErrorActionPreference = "Stop"

$CommandArguments = @(
    "-m", "cumcm_agent.ingestion.visual_enhancement_cli",
    "--provider", $Provider,
    "--private-root", $PrivateRoot,
    "--max-pages", $MaxPages,
    "--detail", $Detail,
    "--dpi", $Dpi,
    "--max-output-tokens", $MaxOutputTokens
)

if (-not [string]::IsNullOrWhiteSpace($Model)) {
    $CommandArguments += @("--model", $Model)
}
if (-not [string]::IsNullOrWhiteSpace($BaseUrl)) {
    $CommandArguments += @("--base-url", $BaseUrl)
}
if (-not [string]::IsNullOrWhiteSpace($ApiKeyEnv)) {
    $CommandArguments += @("--api-key-env", $ApiKeyEnv)
}
foreach ($Value in $DocumentId) {
    $CommandArguments += @("--document-id", $Value)
}
foreach ($Value in $QueueItemId) {
    $CommandArguments += @("--queue-item-id", $Value)
}
if ($RetryFailed) {
    $CommandArguments += "--retry-failed"
}
if ($Overwrite) {
    $CommandArguments += "--overwrite"
}
if ($Execute) {
    $CommandArguments += "--execute"
}

& python @CommandArguments
if ($LASTEXITCODE -ne 0) {
    throw "Visual enhancement command failed with exit code $LASTEXITCODE."
}
