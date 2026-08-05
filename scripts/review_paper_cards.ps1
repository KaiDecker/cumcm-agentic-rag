param(
    [Parameter(Mandatory, Position = 0)]
    [ValidateSet(
        "list",
        "show",
        "approve",
        "reject",
        "request-correction",
        "add-note",
        "publish"
    )]
    [string]$Command,

    [string]$PrivateRoot = "data/private",
    [string]$CardRoot = "data/cards",

    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$RemainingArguments = @()
)

$ErrorActionPreference = "Stop"
$CommandArguments = @(
    "-m",
    "cumcm_agent.cards.review_publication_cli",
    "--private-root",
    $PrivateRoot,
    "--card-root",
    $CardRoot,
    $Command
)
$CommandArguments += $RemainingArguments

& python @CommandArguments
if ($LASTEXITCODE -ne 0) {
    throw "PaperCard review command failed with exit code $LASTEXITCODE."
}
