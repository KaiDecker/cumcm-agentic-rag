param(
    [Parameter(Mandatory, Position = 0)]
    [ValidateSet(
        "list",
        "show",
        "approve",
        "reject",
        "request-correction",
        "add-note"
    )]
    [string]$Command,

    [string]$PrivateRoot = "data/private",

    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$RemainingArguments = @()
)

$ErrorActionPreference = "Stop"

$CommandArguments = @(
    "-m",
    "cumcm_agent.ingestion.visual_adjudication_cli",
    "--private-root",
    $PrivateRoot,
    $Command
)
$CommandArguments += $RemainingArguments

& python @CommandArguments
if ($LASTEXITCODE -ne 0) {
    throw "Visual adjudication command failed with exit code $LASTEXITCODE."
}
