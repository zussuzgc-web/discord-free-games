# Triggers the GitHub Actions workflow (workflow_dispatch) that checks for free
# Steam/Epic games and posts new ones to Discord.
#
# Run by Windows Task Scheduler every 30 minutes (see register-task.ps1).
# Uses the current user's `gh` CLI login; no tokens or secrets are stored here.
# Log: <repo>\.local\dispatch.log (git-ignored).

$ErrorActionPreference = 'Stop'
$repo = 'zussuzgc-web/discord-free-games'
$workflow = 'free-games.yml'

$root = Split-Path -Parent $PSScriptRoot
$logDir = Join-Path $root '.local'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$log = Join-Path $logDir 'dispatch.log'
$stamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'

try {
    $gh = (Get-Command gh -ErrorAction SilentlyContinue | Select-Object -First 1).Source
    if (-not $gh) { $gh = 'C:\Program Files\GitHub CLI\gh.exe' }
    if (-not (Test-Path -LiteralPath $gh)) { throw "gh.exe not found" }

    $out = (& $gh workflow run $workflow -R $repo 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0) { throw "gh exited with $LASTEXITCODE : $out" }
    Add-Content -LiteralPath $log -Encoding UTF8 -Value "$stamp OK $out"
} catch {
    Add-Content -LiteralPath $log -Encoding UTF8 -Value "$stamp ERROR $($_.Exception.Message)"
    exit 1
}

# Keep the log small.
try {
    $lines = @(Get-Content -LiteralPath $log -Encoding UTF8)
    if ($lines.Count -gt 400) {
        $lines | Select-Object -Last 200 | Set-Content -LiteralPath $log -Encoding UTF8
    }
} catch { }
