$ErrorActionPreference = "Stop"

$taskNames = @(
    "Local Ollama Discord Bot",
    "Local Ollama Discord Bot Watchdog"
)
foreach ($taskName in $taskNames) {
    $task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
    if ($null -eq $task) {
        Write-Host "Scheduled task is not installed: $taskName"
        continue
    }
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
    Write-Host "Removed scheduled task: $taskName"
}
