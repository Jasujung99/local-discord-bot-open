$ErrorActionPreference = "Stop"

$taskName = "Local Ollama Discord Bot"
$watchdogTaskName = "Local Ollama Discord Bot Watchdog"
$botDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$scriptPath = Join-Path $botDir "start-bot.ps1"
$watchdogPath = Join-Path $botDir "watchdog-bot.ps1"
$powershellPath = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
$taskUser = "$env:USERDOMAIN\$env:USERNAME"
$principal = New-ScheduledTaskPrincipal -UserId $taskUser -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -RestartCount 999 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -MultipleInstances IgnoreNew

$action = New-ScheduledTaskAction `
    -Execute $powershellPath `
    -Argument ('-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File "{0}"' -f $scriptPath) `
    -WorkingDirectory $botDir
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $taskUser
Register-ScheduledTask `
    -TaskName $taskName `
    -Action $action `
    -Trigger $trigger `
    -Principal $principal `
    -Settings $settings `
    -Description "Supervises a local Ollama-backed Discord bot." `
    -Force | Out-Null

$watchdogAction = New-ScheduledTaskAction `
    -Execute $powershellPath `
    -Argument ('-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File "{0}"' -f $watchdogPath) `
    -WorkingDirectory $botDir
$watchdogTriggers = @(
    (New-ScheduledTaskTrigger -AtLogOn -User $taskUser),
    (New-ScheduledTaskTrigger `
        -Once `
        -At (Get-Date).AddMinutes(1) `
        -RepetitionInterval (New-TimeSpan -Minutes 2) `
        -RepetitionDuration (New-TimeSpan -Days 3650))
)
Register-ScheduledTask `
    -TaskName $watchdogTaskName `
    -Action $watchdogAction `
    -Trigger $watchdogTriggers `
    -Principal $principal `
    -Settings $settings `
    -Description "Restarts the local Ollama Discord bot if its process disappears." `
    -Force | Out-Null

Write-Host "Registered scheduled tasks:"
Write-Host "- $taskName"
Write-Host "- $watchdogTaskName"
