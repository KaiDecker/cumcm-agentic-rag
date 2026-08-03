param(
    [string]$Model = "qwen3.7-flash",
    [string]$BaseUrl = "https://dashscope.aliyuncs.com/compatible-mode/v1",
    [string]$ApiKeyEnv = "DASHSCOPE_API_KEY",
    [switch]$Execute
)

$ErrorActionPreference = "Stop"

$Arguments = @(
    "-m", "cumcm_agent.llm.qwen_cli",
    "--model", $Model,
    "--base-url", $BaseUrl,
    "--api-key-env", $ApiKeyEnv
)

if ($Execute) {
    $Arguments += "--execute"
}

& python @Arguments
if ($LASTEXITCODE -ne 0) {
    throw "Qwen probe failed with exit code $LASTEXITCODE."
}
