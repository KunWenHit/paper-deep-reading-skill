[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$SkillDir = Resolve-Path (Join-Path $ScriptDir "..")
$ProjectRoot = Resolve-Path (Join-Path $ScriptDir "..\..\..")
$Source = Join-Path $SkillDir "commands\paper-read.md"

if (-not (Test-Path $Source)) {
    throw "未找到命令模板源文件：$Source"
}

$Targets = @(
    (Join-Path $ProjectRoot ".claude\commands\paper-read.md"),
    (Join-Path $ProjectRoot ".codex\commands\paper-read.md")
)

foreach ($Target in $Targets) {
    $TargetDir = Split-Path -Parent $Target
    New-Item -ItemType Directory -Force -Path $TargetDir | Out-Null
    Copy-Item -LiteralPath $Source -Destination $Target -Force
    Write-Host "[paper-deep-reading] Installed slash command: $Target"
}

Write-Host "[paper-deep-reading] Slash command install complete."
