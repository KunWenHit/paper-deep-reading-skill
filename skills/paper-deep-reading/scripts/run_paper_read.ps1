[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [string]$Paper,

    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$RemainingArgs
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Runner = Join-Path $ScriptDir "run_paper_read.py"

$ArgsList = @($Runner)
if (-not [string]::IsNullOrWhiteSpace($Paper)) {
    $ArgsList += $Paper
}
if ($RemainingArgs) {
    $ArgsList += $RemainingArgs
}

python @ArgsList
exit $LASTEXITCODE
