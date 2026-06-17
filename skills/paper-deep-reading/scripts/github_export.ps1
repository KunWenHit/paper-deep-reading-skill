[CmdletBinding()]
param(
    [string]$RepoUrl,
    [string]$Branch = "main"
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Resolve-Path (Join-Path $ScriptDir "..\..\..")
Set-Location $ProjectRoot

if (-not (Test-Path ".git")) {
    Write-Host "[paper-deep-reading] Not a Git repository. Running git init."
    git init
}

$RequiredIgnore = @(
    "# Python",
    "__pycache__/",
    "*.pyc",
    ".venv/",
    "venv/",
    ".env",
    "# Generated outputs",
    "outputs/*",
    "!outputs/",
    "!outputs/.gitkeep",
    "!outputs/paper_deep_reading/",
    "!outputs/paper_deep_reading/.gitkeep",
    "*.docx",
    "*.pdf",
    "*.tmp",
    "# Raw papers",
    "papers/*",
    "!papers/",
    "!papers/.gitkeep",
    "!papers/inbox/",
    "!papers/inbox/.gitkeep",
    "# Runtime memory DB: keep private by default",
    "skills/paper-deep-reading/data/*.jsonl",
    "!skills/paper-deep-reading/data/*.example.jsonl"
)

if (-not (Test-Path ".gitignore")) {
    New-Item -ItemType File -Path ".gitignore" | Out-Null
}

$CurrentIgnore = Get-Content -Raw ".gitignore"
foreach ($Line in $RequiredIgnore) {
    if ($Line -eq "") {
        continue
    }
    if ($CurrentIgnore -notmatch [regex]::Escape($Line)) {
        Add-Content -Path ".gitignore" -Value $Line
        $CurrentIgnore += "`n$Line"
    }
}

$DataDir = Join-Path $ProjectRoot "skills\paper-deep-reading\data"
if (Test-Path $DataDir) {
    $PrivateRecords = Get-ChildItem -Path $DataDir -Filter "*.jsonl" |
        Where-Object { $_.Name -notlike "*.example.jsonl" -and $_.Length -gt 0 }
    if ($PrivateRecords) {
        Write-Host "[paper-deep-reading] Non-empty private JSONL memory records detected. They will not be committed by default:"
        foreach ($Item in $PrivateRecords) {
            Write-Host "  - $($Item.FullName)"
        }
        Write-Host "[paper-deep-reading] Only *.example.jsonl is intended for GitHub; real data/*.jsonl is ignored."
    }
}

$StagePaths = @(
    "skills/paper-deep-reading/",
    ".claude/commands/paper-read.md",
    ".codex/commands/paper-read.md",
    ".gitignore",
    "papers/.gitkeep",
    "papers/inbox/.gitkeep",
    "outputs/.gitkeep",
    "outputs/paper_deep_reading/.gitkeep"
)

foreach ($Path in $StagePaths) {
    if (Test-Path $Path) {
        git add -- $Path
    }
}

$Staged = git diff --cached --name-only
if ($Staged) {
    Write-Host "[paper-deep-reading] Staged files:"
    $Staged | ForEach-Object { Write-Host "  - $_" }
    git commit -m "Make paper deep reading skill globally installable"
} else {
    Write-Host "[paper-deep-reading] No staged changes to commit."
}

if ([string]::IsNullOrWhiteSpace($RepoUrl)) {
    Write-Host "[paper-deep-reading] RepoUrl was not provided. Local commit step is complete; rerun with -RepoUrl to push."
    exit 0
}

$ExistingOrigin = ""
$RemoteNames = git remote
if ($RemoteNames -contains "origin") {
    $ExistingOrigin = git remote get-url origin
}

if ([string]::IsNullOrWhiteSpace($ExistingOrigin)) {
    git remote add origin $RepoUrl
    Write-Host "[paper-deep-reading] Added remote origin: $RepoUrl"
} else {
    Write-Host "[paper-deep-reading] Existing remote origin: $ExistingOrigin"
}

git branch -M $Branch
git push -u origin $Branch
if ($LASTEXITCODE -ne 0) {
    throw "git push failed. Please check GitHub credentials or repository permissions."
}
