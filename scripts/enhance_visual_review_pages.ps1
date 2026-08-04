param(
    [string]$Profile = "",
    [string]$Provider = "",
    [string]$PrivateRoot = "data/private",
    [string[]]$DocumentId = @(),
    [string[]]$QueueItemId = @(),
    [ValidateRange(1, 25)]
    [int]$MaxPages = 5,
    [ValidateSet("low", "high", "original", "auto")]
    [string]$Detail = "high",
    [ValidateRange(72, 300)]
    [int]$Dpi = 144,
    [int]$MaxOutputTokens = 0,
    [double]$TimeoutSeconds = 0,
    [string]$Model = "",
    [string]$BaseUrl = "",
    [string]$ApiKeyEnv = "",
    [switch]$RetryFailed,
    [switch]$RetryCorrectionRequested,
    [switch]$Overwrite,
    [switch]$Execute
)

$ErrorActionPreference = "Stop"

if (
    -not [string]::IsNullOrWhiteSpace($Profile) -and
    -not [string]::IsNullOrWhiteSpace($Provider)
) {
    throw "-Profile and -Provider cannot be used together."
}
if (
    -not [string]::IsNullOrWhiteSpace($Profile) -and
    $Profile -notin @(
        "disabled",
        "openai",
        "deepseek_qwen",
        "qwen",
        "third_party_codex"
    )
) {
    throw "Unsupported routing profile: $Profile"
}
if (
    -not [string]::IsNullOrWhiteSpace($Provider) -and
    $Provider -notin @(
        "qwen",
        "openai",
        "third_party_codex"
    )
) {
    throw "Unsupported explicit vision provider: $Provider"
}
if ($MaxOutputTokens -lt 0 -or $MaxOutputTokens -gt 131072) {
    throw "-MaxOutputTokens must be 0 or between 1 and 131072."
}
if ($TimeoutSeconds -lt 0 -or $TimeoutSeconds -gt 600) {
    throw "-TimeoutSeconds must be 0 or greater than 0 and at most 600."
}

$CommandArguments = @(
    "-m", "cumcm_agent.ingestion.visual_enhancement_cli",
    "--private-root", $PrivateRoot,
    "--max-pages", $MaxPages,
    "--detail", $Detail,
    "--dpi", $Dpi
)

if (-not [string]::IsNullOrWhiteSpace($Profile)) {
    $CommandArguments += @("--profile", $Profile)
}
if (-not [string]::IsNullOrWhiteSpace($Provider)) {
    $CommandArguments += @("--provider", $Provider)
}
if ($MaxOutputTokens -gt 0) {
    $CommandArguments += @("--max-output-tokens", $MaxOutputTokens)
}
if ($TimeoutSeconds -gt 0) {
    $CommandArguments += @("--timeout-seconds", $TimeoutSeconds)
}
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
if ($RetryCorrectionRequested) {
    $CommandArguments += "--retry-correction-requested"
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
