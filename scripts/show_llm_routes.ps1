param(
    [string]$Profile = ""
)

$ErrorActionPreference = "Stop"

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

$Arguments = @("-m", "cumcm_agent.llm.routing_cli")
if (-not [string]::IsNullOrWhiteSpace($Profile)) {
    $Arguments += @("--profile", $Profile)
}

& python @Arguments
if ($LASTEXITCODE -ne 0) {
    throw "LLM route inspection failed with exit code $LASTEXITCODE."
}
