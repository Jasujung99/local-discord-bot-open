$ErrorActionPreference = "Stop"

$taskName = "Local Ollama Discord Bot"
$botDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$botScript = Join-Path $botDir "bot.py"
$watchdogLog = Join-Path $botDir "bot-watchdog.log"

$running = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
    $_.Name -eq "python.exe" -and $_.CommandLine -like ("*" + $botScript + "*")
}
if ($running) {
    exit 0
}

$task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
if ($null -eq $task) {
    Add-Content -LiteralPath $watchdogLog -Value (
        "{0} watchdog: main task is missing" -f (Get-Date).ToString("s")
    )
    exit 1
}
if ($task.State -eq "Running") {
    Stop-ScheduledTask -TaskName $taskName
    Start-Sleep -Seconds 2
}
Start-ScheduledTask -TaskName $taskName
Add-Content -LiteralPath $watchdogLog -Value (
    "{0} watchdog: restarted missing bot process" -f (Get-Date).ToString("s")
)
