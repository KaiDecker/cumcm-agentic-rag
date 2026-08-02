param(
    [string]$Prompt = "Reply with one concise sentence confirming the API is reachable.",
    [int]$MaxOutputTokens = 256,
    [switch]$Json,
    [switch]$Execute
)

$ErrorActionPreference = "Stop"

$Arguments = @(
    "-m",
    "cumcm_agent.llm.deepseek_cli",
    "--prompt",
    $Prompt,
    "--max-output-tokens",
    $MaxOutputTokens
)

if ($Json) {
    $Arguments += "--json"
}
if ($Execute) {
    $Arguments += "--execute"
}

python @Arguments
if ($LASTEXITCODE -ne 0) {
    throw "DeepSeek smoke test failed with exit code $LASTEXITCODE."
}
