# plms2Calendar Windows Setup Script
# Run as Administrator in PowerShell:
#   Right-click PowerShell -> "Run as Administrator"
#   cd to project directory, then: .\setup\setup_windows.ps1

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $PSScriptRoot
$VenvPath = Join-Path $ScriptDir ".venv"
$VenvPython = Join-Path $VenvPath "Scripts\python.exe"
$MainScript = Join-Path $ScriptDir "main.py"
$TaskName = "plms2Calendar"

Write-Host "=== plms2Calendar Windows Setup ===" -ForegroundColor Cyan
Write-Host "Project directory: $ScriptDir"

# 1. Create virtual environment
if (-not (Test-Path $VenvPython)) {
    Write-Host "[+] Creating virtual environment..." -ForegroundColor Green
    python -m venv $VenvPath
}

Write-Host "[+] Installing dependencies..." -ForegroundColor Green
& $VenvPython -m pip install --quiet --upgrade pip
& $VenvPython -m pip install --quiet -r (Join-Path $ScriptDir "requirements.txt")

Write-Host "[+] Installing Playwright Chromium..." -ForegroundColor Green
& $VenvPython -m playwright install chromium

# 2. Ensure .env exists
$EnvFile = Join-Path $ScriptDir ".env"
if (-not (Test-Path $EnvFile)) {
    Copy-Item (Join-Path $ScriptDir ".env.example") $EnvFile
    Write-Host ""
    Write-Host "!!! IMPORTANT: Edit $EnvFile and fill in your POSTECH ID/PW and Google Calendar settings." -ForegroundColor Yellow
    Write-Host "Then run this script again." -ForegroundColor Yellow
    exit 1
}

# 3. Check Google credentials
$CredFile = Join-Path $ScriptDir "credentials\client_secret.json"
if (-not (Test-Path $CredFile)) {
    Write-Host ""
    Write-Host "!!! IMPORTANT: Place your Google OAuth2 credentials at:" -ForegroundColor Yellow
    Write-Host "    $CredFile" -ForegroundColor Yellow
    Write-Host "See README.md for instructions on creating Google Cloud credentials." -ForegroundColor Yellow
    exit 1
}

# 4. First-time Google OAuth (opens browser)
$TokenFile = Join-Path $ScriptDir "credentials\token.json"
if (-not (Test-Path $TokenFile)) {
    Write-Host "[+] Performing first-time Google OAuth2 authorization (browser will open)..." -ForegroundColor Green
    $authScript = @"
import sys
sys.path.insert(0, r'$ScriptDir')
from gcal.auth import get_credentials
get_credentials()
print('[+] Google authorization successful.')
"@
    & $VenvPython -c $authScript
}

# 5. Register Windows Task Scheduler task
Write-Host "[+] Registering Windows Task Scheduler task..." -ForegroundColor Green

# Remove existing task if present
Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue

$Action = New-ScheduledTaskAction `
    -Execute $VenvPython `
    -Argument "`"$MainScript`"" `
    -WorkingDirectory $ScriptDir

# Run every 6 hours
$Trigger = New-ScheduledTaskTrigger `
    -RepetitionInterval (New-TimeSpan -Hours 6) `
    -Once `
    -At (Get-Date)

$Settings = New-ScheduledTaskSettingsSet `
    -ExecutionTimeLimit (New-TimeSpan -Hours 1) `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 5) `
    -StartWhenAvailable

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger $Trigger `
    -Settings $Settings `
    -Description "Syncs PLMS assignments to Google Calendar every 6 hours" `
    -RunLevel Highest `
    -Force | Out-Null

Write-Host ""
Write-Host "=== Setup complete! ===" -ForegroundColor Cyan
Write-Host "The sync will run every 6 hours automatically."
Write-Host ""
Write-Host "Useful commands:"
Write-Host "  Run now:         Start-ScheduledTask -TaskName '$TaskName'"
Write-Host "  View task:       Get-ScheduledTask -TaskName '$TaskName'"
Write-Host "  Remove task:     Unregister-ScheduledTask -TaskName '$TaskName'"
Write-Host "  Run manually:    & '$VenvPython' '$MainScript'"
