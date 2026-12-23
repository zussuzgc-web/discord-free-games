# Registers (or updates) a Windows Task Scheduler job that calls dispatch.ps1
# every 30 minutes, so new free games reach Discord even when GitHub's own
# `schedule` is delayed or dropped. Runs only while the current user is logged on.
#
# Usage:   powershell -ExecutionPolicy Bypass -File scripts\register-task.ps1
# Check:   Get-ScheduledTask -TaskName FreeGamesDiscord-Dispatch | Get-ScheduledTaskInfo
# Test:    Start-ScheduledTask -TaskName FreeGamesDiscord-Dispatch
# Remove:  Unregister-ScheduledTask -TaskName FreeGamesDiscord-Dispatch

param(
    [string]$TaskName = 'FreeGamesDiscord-Dispatch',
    [int]$EveryMinutes = 30
)

$ErrorActionPreference = 'Stop'
$dispatch = Join-Path $PSScriptRoot 'dispatch.ps1'
if (-not (Test-Path -LiteralPath $dispatch)) { throw "Not found: $dispatch" }

$action = New-ScheduledTaskAction -Execute 'powershell.exe' `
    -Argument ('-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File "{0}"' -f $dispatch)
$trigger = New-ScheduledTaskTrigger -Once -At ((Get-Date).AddMinutes(1)) `
    -RepetitionInterval (New-TimeSpan -Minutes $EveryMinutes)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 5)
$principal = New-ScheduledTaskPrincipal -UserId ("{0}\{1}" -f $env:USERDOMAIN, $env:USERNAME) `
    -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger `
    -Settings $settings -Principal $principal -Force `
    -Description 'Triggers free-games.yml workflow (free Steam/Epic games to Discord) every 30 minutes.' | Out-Null

Write-Host "Task '$TaskName' registered: every $EveryMinutes min -> $dispatch"
