param(
    [string]$Model = "gpt-5.6-sol",
    [string]$ApiKeyEnv = "CODEX_API_KEY",
    [string]$CodexExecutable = "codex",
    [string]$CodexProfile = "",
    [switch]$Execute
)

$ErrorActionPreference = "Stop"

$Arguments = @(
    "-m", "cumcm_agent.llm.third_party_codex_cli",
    "--model", $Model,
    "--api-key-env", $ApiKeyEnv,
    "--codex-executable", $CodexExecutable
)
if (-not [string]::IsNullOrWhiteSpace($CodexProfile)) {
    $Arguments += @("--codex-profile", $CodexProfile)
}
if ($Execute) {
    $Arguments += "--execute"
}

& python @Arguments
if ($LASTEXITCODE -ne 0) {
    throw "Third-party Codex probe failed with exit code $LASTEXITCODE."
}
