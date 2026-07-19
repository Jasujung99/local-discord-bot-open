$ErrorActionPreference = "Stop"

$taskName = "Local Ollama Discord Bot"
$botDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$botScript = Join-Path $botDir "bot.py"
$watchdogLog = Join-Path $botDir "bot-watchdog.log"
$supervisorMutexName = "Local\LocalOllamaDiscordBot"

function Test-SupervisorMutexHeld {
    try {
        $mutex = [System.Threading.Mutex]::OpenExisting($supervisorMutexName)
    }
    catch [System.Threading.WaitHandleCannotBeOpenedException] {
        return $false
    }
    catch {
        Add-Content -LiteralPath $watchdogLog -Value (
            "{0} watchdog: unable to inspect supervisor mutex; leaving task unchanged: {1}" -f `
                (Get-Date).ToString("s"), $_.Exception.Message
        )
        return $true
    }

    try {
        $acquired = $false
        try {
            $acquired = $mutex.WaitOne(0)
        }
        catch [System.Threading.AbandonedMutexException] {
            $acquired = $true
        }

        if ($acquired) {
            $mutex.ReleaseMutex()
            return $false
        }
        return $true
    }
    finally {
        $mutex.Dispose()
    }
}

$running = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
    $_.Name -eq "python.exe" -and $_.CommandLine -like ("*" + $botScript + "*")
}
if ($running) {
    exit 0
}

# A healthy supervisor deliberately has no Python child while it waits through
# restart backoff. Do not reset that backoff by restarting the scheduled task.
if (Test-SupervisorMutexHeld) {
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
