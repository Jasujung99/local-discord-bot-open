$ErrorActionPreference = "Stop"

$botDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$venvDir = Join-Path $botDir ".venv"

if (-not (Test-Path $venvDir)) {
    py -3 -m venv $venvDir
}

$python = Join-Path $venvDir "Scripts\python.exe"
& $python -m pip install --upgrade pip
& $python -m pip install -r (Join-Path $botDir "requirements.txt")

if (-not (Test-Path (Join-Path $botDir ".env"))) {
    Copy-Item (Join-Path $botDir ".env.example") (Join-Path $botDir ".env")
    Write-Host "Created .env. Add your Discord token, guild, and channel before starting."
}

Write-Host "Setup complete. Run .\start-bot.ps1 after editing .env."
