[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"

$UserSkillRoot = Join-Path $env:USERPROFILE ".agents\skills"
$TargetSkill = Join-Path $UserSkillRoot "paper-deep-reading"
$GlobalHome = Join-Path $env:USERPROFILE ".paper-deep-reading"
$GlobalData = Join-Path $GlobalHome "data"
$AgentsFile = Join-Path $env:USERPROFILE ".codex\AGENTS.md"

if (Test-Path -LiteralPath $TargetSkill) {
    $Item = Get-Item -LiteralPath $TargetSkill -Force
    if (($Item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        Remove-Item -LiteralPath $TargetSkill -Force
    } else {
        Remove-Item -LiteralPath $TargetSkill -Recurse -Force
    }
    Write-Host "[paper-deep-reading] Removed global skill: $TargetSkill"
} else {
    Write-Host "[paper-deep-reading] Global skill path does not exist: $TargetSkill"
}

if (Test-Path -LiteralPath $AgentsFile) {
    $StartMarker = "<!-- PAPER_DEEP_READING_GLOBAL_START -->"
    $EndMarker = "<!-- PAPER_DEEP_READING_GLOBAL_END -->"
    $Pattern = "(?s)\r?\n?" + [regex]::Escape($StartMarker) + ".*?" + [regex]::Escape($EndMarker) + "\r?\n?"
    $Existing = Get-Content -Raw -Encoding UTF8 -LiteralPath $AgentsFile
    $Updated = [regex]::Replace($Existing, $Pattern, "`r`n").TrimEnd() + "`r`n"
    Set-Content -LiteralPath $AgentsFile -Value $Updated -Encoding UTF8
    Write-Host "[paper-deep-reading] Removed AGENTS.md global instruction block."
}

Write-Host "[paper-deep-reading] Runtime data was preserved: $GlobalData"
Write-Host "[paper-deep-reading] For full cleanup, manually delete: $GlobalHome"
