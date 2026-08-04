param(
    [string]$Profile = "",
    [string]$Provider = "",
    [string]$PrivateRoot = "data/private",
    [string[]]$DocumentId = @(),
    [ValidateRange(1, 10)]
    [int]$MaxDocuments = 2,
    [ValidateRange(5000, 500000)]
    [int]$MaxInputCharacters = 120000,
    [ValidateRange(1, 131072)]
    [int]$MaxOutputTokens = 8192,
    [double]$TimeoutSeconds = 0,
    [string]$Model = "",
    [string]$BaseUrl = "",
    [string]$ApiKeyEnv = "",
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
        "deepseek",
        "openai",
        "qwen",
        "third_party_codex"
    )
) {
    throw "Unsupported explicit text provider: $Provider"
}

if ($TimeoutSeconds -lt 0 -or $TimeoutSeconds -gt 600) {
    throw "-TimeoutSeconds must be 0 or greater than 0 and at most 600."
}

$CommandArguments = @(
    "-m", "cumcm_agent.cards.draft_generation_cli",
    "--private-root", $PrivateRoot,
    "--max-documents", $MaxDocuments,
    "--max-input-characters", $MaxInputCharacters,
    "--max-output-tokens", $MaxOutputTokens
)

if (-not [string]::IsNullOrWhiteSpace($Profile)) {
    $CommandArguments += @("--profile", $Profile)
}
if (-not [string]::IsNullOrWhiteSpace($Provider)) {
    $CommandArguments += @("--provider", $Provider)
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
if ($Overwrite) {
    $CommandArguments += "--overwrite"
}
if ($Execute) {
    $CommandArguments += "--execute"
}

& python @CommandArguments
if ($LASTEXITCODE -ne 0) {
    throw "PaperCard draft generation failed with exit code $LASTEXITCODE."
}
