$ErrorActionPreference = "Stop"

$botDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $botDir ".venv\Scripts\python.exe"
$botScript = Join-Path $botDir "bot.py"
$supervisorLog = Join-Path $botDir "bot-supervisor.log"
$stdoutLog = Join-Path $botDir "bot.out.log"
$stderrLog = Join-Path $botDir "bot.err.log"
if (-not (Test-Path $python)) {
    throw "Virtual environment not found. Run .\setup.ps1 first."
}

$createdNew = $false
$mutex = [System.Threading.Mutex]::new($true, "Local\LocalOllamaDiscordBot", [ref]$createdNew)
if (-not $createdNew) {
    Write-Host "Local Ollama Discord Bot supervisor is already running."
    $mutex.Dispose()
    exit 0
}

$existing = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
    $_.Name -eq "python.exe" -and $_.CommandLine -like ("*" + $botScript + "*")
}
if ($existing) {
    Write-Host "Local Ollama Discord Bot process is already running."
    $mutex.ReleaseMutex()
    $mutex.Dispose()
    exit 0
}

foreach ($logPath in @($supervisorLog, $stdoutLog, $stderrLog)) {
    if ((Test-Path $logPath) -and (Get-Item $logPath).Length -gt 5MB) {
        $previousLog = $logPath -replace '\.log$', '.previous.log'
        Move-Item -LiteralPath $logPath -Destination $previousLog -Force
    }
}

$env:PYTHONUNBUFFERED = "1"
$restartDelay = 5
try {
    while ($true) {
        $startedAt = Get-Date
        Add-Content -LiteralPath $supervisorLog -Value (
            "{0} supervisor: starting bot" -f $startedAt.ToString("s")
        )
        try {
            $savedErrorAction = $ErrorActionPreference
            $ErrorActionPreference = "Continue"
            try {
                & $python $botScript 1>> $stdoutLog 2>> $stderrLog
                $exitCode = $LASTEXITCODE
            }
            finally {
                $ErrorActionPreference = $savedErrorAction
            }
        }
        catch {
            $exitCode = -1
            Add-Content -LiteralPath $supervisorLog -Value (
                "{0} supervisor error: {1}" -f (Get-Date).ToString("s"), $_.Exception.Message
            )
        }

        $uptime = (Get-Date) - $startedAt
        $currentDelay = $restartDelay
        Add-Content -LiteralPath $supervisorLog -Value (
            "{0} supervisor: bot exited code={1}; uptime={2}s; restart in {3}s" -f `
                (Get-Date).ToString("s"), $exitCode, [math]::Round($uptime.TotalSeconds), $currentDelay
        )
        if ($uptime.TotalMinutes -ge 5) {
            $restartDelay = 5
        }
        else {
            $restartDelay = [math]::Min($restartDelay * 2, 60)
        }
        Start-Sleep -Seconds $currentDelay
    }
}
finally {
    $mutex.ReleaseMutex()
    $mutex.Dispose()
}
