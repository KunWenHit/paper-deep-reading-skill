[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"

$TargetSkill = Join-Path $env:USERPROFILE ".agents\skills\paper-deep-reading"
$SkillFile = Join-Path $TargetSkill "SKILL.md"
$Runner = Join-Path $TargetSkill "scripts\run_paper_read.py"
$AgentsFile = Join-Path $env:USERPROFILE ".codex\AGENTS.md"
$GlobalInbox = Join-Path $env:USERPROFILE ".paper-deep-reading\papers\inbox"
$GlobalOutputs = Join-Path $env:USERPROFILE ".paper-deep-reading\outputs"
$GlobalData = Join-Path $env:USERPROFILE ".paper-deep-reading\data"

$Failures = New-Object System.Collections.Generic.List[string]

if (-not (Test-Path -LiteralPath $SkillFile)) {
    $Failures.Add("Missing global SKILL.md: $SkillFile")
}
if (-not (Test-Path -LiteralPath $AgentsFile)) {
    $Failures.Add("Missing Codex AGENTS.md: $AgentsFile")
} else {
    $AgentsText = Get-Content -Raw -Encoding UTF8 -LiteralPath $AgentsFile
    if ($AgentsText -notmatch "<!-- PAPER_DEEP_READING_GLOBAL_START -->") {
        $Failures.Add("AGENTS.md does not contain paper-deep-reading global block.")
    }
}
foreach ($Path in @($GlobalInbox, $GlobalOutputs, $GlobalData)) {
    if (-not (Test-Path -LiteralPath $Path)) {
        $Failures.Add("Missing runtime directory: $Path")
    }
}

if (Test-Path -LiteralPath $Runner) {
    & python $Runner --help | Out-Host
    if ($LASTEXITCODE -ne 0) {
        $Failures.Add("run_paper_read.py --help failed with exit code $LASTEXITCODE.")
    }
} else {
    $Failures.Add("Missing runner: $Runner")
}

if ($Failures.Count -gt 0) {
    Write-Host "[paper-deep-reading] Global self-test failed:"
    foreach ($Failure in $Failures) {
        Write-Host "  - $Failure"
    }
    exit 1
}

Write-Host "[paper-deep-reading] Global self-test passed."
Write-Host "[paper-deep-reading] Global skill: $TargetSkill"
Write-Host "[paper-deep-reading] Global inbox: $GlobalInbox"
Write-Host "[paper-deep-reading] Global outputs: $GlobalOutputs"
Write-Host "[paper-deep-reading] Global data: $GlobalData"
Write-Host "[paper-deep-reading] Invocation: `$paper-deep-reading <PDF path> or `$paper-deep-reading"
