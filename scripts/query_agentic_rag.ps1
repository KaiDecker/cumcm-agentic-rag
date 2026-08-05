param(
    [Parameter(Mandatory)]
    [string]$Question,
    [string]$Profile = "",
    [string]$PrivateRoot = "data/private",
    [string]$CardRoot = "data/cards",
    [string]$ResponseLanguage = "zh-CN",
    [ValidateRange(1, 20)]
    [int]$Limit = 5,
    [ValidateRange(1, 5)]
    [int]$MaxSearchQueries = 3,
    [ValidateRange(1, 100)]
    [int]$MaxEvidenceItems = 30,
    [ValidateRange(1, 131072)]
    [int]$MaxOutputTokens = 4096,
    [string]$Model = "",
    [int]$YearFrom = 0,
    [int]$YearTo = 0,
    [int]$SimulationYear = 0,
    [string]$Contest = "",
    [string]$ProblemCode = "",
    [string[]]$PaperKind = @(),
    [string[]]$EvidenceLevel = @(),
    [string[]]$Method = @(),
    [switch]$Json,
    [switch]$Execute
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

$CommandArguments = @(
    "-m", "cumcm_agent.agent.cli",
    "--private-root", $PrivateRoot,
    "--card-root", $CardRoot,
    "--question", $Question,
    "--response-language", $ResponseLanguage,
    "--limit", $Limit,
    "--max-search-queries", $MaxSearchQueries,
    "--max-evidence-items", $MaxEvidenceItems,
    "--max-output-tokens", $MaxOutputTokens
)

if (-not [string]::IsNullOrWhiteSpace($Profile)) {
    $CommandArguments += @("--profile", $Profile)
}
if (-not [string]::IsNullOrWhiteSpace($Model)) {
    $CommandArguments += @("--model", $Model)
}
if ($YearFrom -gt 0) {
    $CommandArguments += @("--year-from", $YearFrom)
}
if ($YearTo -gt 0) {
    $CommandArguments += @("--year-to", $YearTo)
}
if ($SimulationYear -gt 0) {
    $CommandArguments += @("--simulation-year", $SimulationYear)
}
if (-not [string]::IsNullOrWhiteSpace($Contest)) {
    $CommandArguments += @("--contest", $Contest)
}
if (-not [string]::IsNullOrWhiteSpace($ProblemCode)) {
    $CommandArguments += @("--problem-code", $ProblemCode)
}
foreach ($Value in $PaperKind) {
    $CommandArguments += @("--paper-kind", $Value)
}
foreach ($Value in $EvidenceLevel) {
    $CommandArguments += @("--evidence-level", $Value)
}
foreach ($Value in $Method) {
    $CommandArguments += @("--method", $Value)
}
if ($Json) {
    $CommandArguments += "--json"
}
if ($Execute) {
    $CommandArguments += "--execute"
}

& python @CommandArguments
if ($LASTEXITCODE -ne 0) {
    throw "Agentic RAG query failed with exit code $LASTEXITCODE."
}
