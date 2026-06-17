[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$SkillDir = Resolve-Path (Join-Path $ScriptDir "..")

$UserSkillRoot = Join-Path $env:USERPROFILE ".agents\skills"
$TargetSkill = Join-Path $UserSkillRoot "paper-deep-reading"
$GlobalHome = Join-Path $env:USERPROFILE ".paper-deep-reading"
$GlobalInbox = Join-Path $GlobalHome "papers\inbox"
$GlobalOutputs = Join-Path $GlobalHome "outputs"
$GlobalData = Join-Path $GlobalHome "data"
$CodexDir = Join-Path $env:USERPROFILE ".codex"
$ClaudeDir = Join-Path $env:USERPROFILE ".claude"
$AgentsFile = Join-Path $CodexDir "AGENTS.md"

New-Item -ItemType Directory -Force -Path $UserSkillRoot, $GlobalInbox, $GlobalOutputs, $GlobalData, $CodexDir | Out-Null
foreach ($Name in @("paper_reading_memory.jsonl", "term_memory.jsonl", "module_memory.jsonl")) {
    $Path = Join-Path $GlobalData $Name
    if (-not (Test-Path -LiteralPath $Path)) {
        New-Item -ItemType File -Path $Path | Out-Null
    }
}

if (Test-Path -LiteralPath $TargetSkill) {
    $Item = Get-Item -LiteralPath $TargetSkill -Force
    if (($Item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        Remove-Item -LiteralPath $TargetSkill -Force
    } else {
        $Backup = "$TargetSkill.backup.$(Get-Date -Format 'yyyyMMddHHmmss')"
        Move-Item -LiteralPath $TargetSkill -Destination $Backup
        Write-Host "[paper-deep-reading] Existing global skill directory was moved to: $Backup"
    }
}

$InstallMode = "junction"
try {
    New-Item -ItemType Junction -Path $TargetSkill -Target $SkillDir | Out-Null
} catch {
    $InstallMode = "copy"
    Copy-Item -Path $SkillDir -Destination $TargetSkill -Recurse -Force
}

$StartMarker = "<!-- PAPER_DEEP_READING_GLOBAL_START -->"
$EndMarker = "<!-- PAPER_DEEP_READING_GLOBAL_END -->"
$BlockTemplate = @'
<!-- PAPER_DEEP_READING_GLOBAL_START -->
## Global paper deep reading skill

A global paper-reading skill is installed at:

`__TARGET_SKILL__`

When the user provides a paper PDF path, uploads a PDF, or invokes `$paper-deep-reading`, use this skill to perform academic paper deep reading.

Preferred invocations:
- `$paper-deep-reading <PDF path>`
- `$paper-deep-reading`

If no PDF path is provided, read the newest PDF from:

`__GLOBAL_INBOX__`

Default research focus:
Graph anomaly detection, cross-domain transfer, graph signal processing, spectral methods, filtering, diffusion models, anomaly scoring, and data augmentation.

The skill must generate:
1. chat summary;
2. Word report;
3. terminology cards;
4. module decomposition;
5. reusable JSONL memory records.
<!-- PAPER_DEEP_READING_GLOBAL_END -->
'@
$Block = $BlockTemplate.Replace("__TARGET_SKILL__", $TargetSkill).Replace("__GLOBAL_INBOX__", $GlobalInbox)

$Existing = ""
if (Test-Path -LiteralPath $AgentsFile) {
    $Existing = Get-Content -Raw -Encoding UTF8 -LiteralPath $AgentsFile
}
$Pattern = "(?s)" + [regex]::Escape($StartMarker) + ".*?" + [regex]::Escape($EndMarker)
if ($Existing -match $Pattern) {
    $Updated = [regex]::Replace($Existing, $Pattern, $Block)
} elseif ([string]::IsNullOrWhiteSpace($Existing)) {
    $Updated = $Block + "`r`n"
} else {
    $Updated = $Existing.TrimEnd() + "`r`n`r`n" + $Block + "`r`n"
}
Set-Content -LiteralPath $AgentsFile -Value $Updated -Encoding UTF8

$CommandSource = Join-Path $SkillDir "commands\paper-read.md"
if (Test-Path -LiteralPath $CommandSource) {
    $CodexCommands = Join-Path $CodexDir "commands"
    $ClaudeCommands = Join-Path $ClaudeDir "commands"
    New-Item -ItemType Directory -Force -Path $CodexCommands, $ClaudeCommands | Out-Null
    Copy-Item -LiteralPath $CommandSource -Destination (Join-Path $CodexCommands "paper-read.md") -Force
    Copy-Item -LiteralPath $CommandSource -Destination (Join-Path $ClaudeCommands "paper-read.md") -Force
}

Write-Host "[paper-deep-reading] Global skill installed."
Write-Host "[paper-deep-reading] Install mode: $InstallMode"
Write-Host "[paper-deep-reading] Global skill path: $TargetSkill"
Write-Host "[paper-deep-reading] Global inbox: $GlobalInbox"
Write-Host "[paper-deep-reading] Global outputs: $GlobalOutputs"
Write-Host "[paper-deep-reading] Global data: $GlobalData"
Write-Host "[paper-deep-reading] Recommended invocation: `$paper-deep-reading <PDF path> or `$paper-deep-reading"
