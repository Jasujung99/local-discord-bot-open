$ErrorActionPreference = "Stop"

$botDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $botDir ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Virtual environment not found. Run .\setup.ps1 first."
}

$createdNew = $false
$mutex = [System.Threading.Mutex]::new($true, "Local\LocalOllamaDiscordBot", [ref]$createdNew)
if (-not $createdNew) {
    Write-Host "Local Ollama Discord Bot is already running."
    $mutex.Dispose()
    exit 0
}

try {
    & $python (Join-Path $botDir "bot.py")
}
finally {
    $mutex.ReleaseMutex()
    $mutex.Dispose()
}
