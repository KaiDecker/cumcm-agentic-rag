param(
    [Parameter(Mandatory, Position = 0)]
    [ValidateSet("build", "status", "search")]
    [string]$Command,

    [string]$PrivateRoot = "data/private",
    [string]$CardRoot = "data/cards",

    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$RemainingArguments = @()
)

$ErrorActionPreference = "Stop"
$CommandArguments = @(
    "-m",
    "cumcm_agent.cards.lexical_retrieval_cli",
    "--private-root",
    $PrivateRoot,
    "--card-root",
    $CardRoot,
    $Command
)
$CommandArguments += $RemainingArguments

& python @CommandArguments
if ($LASTEXITCODE -ne 0) {
    throw "PaperCard lexical retrieval command failed with exit code $LASTEXITCODE."
}
