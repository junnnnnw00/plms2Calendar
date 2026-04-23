# plms2Calendar Windows Setup Script
# 관리자 권한 PowerShell에서 실행:
#   .\setup\setup_windows.ps1

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $PSScriptRoot
$VenvPath = Join-Path $ScriptDir ".venv"
$VenvPython = Join-Path $VenvPath "Scripts\python.exe"
$MainScript = Join-Path $ScriptDir "main.py"
$TaskName = "plms2Calendar"

Write-Host "=== plms2Calendar Windows Setup ===" -ForegroundColor Cyan
Write-Host "Project directory: $ScriptDir"

# 1. Create virtual environment and install dependencies
if (-not (Test-Path $VenvPython)) {
    Write-Host "[+] Creating virtual environment..." -ForegroundColor Green
    python -m venv $VenvPath
}

Write-Host "[+] Installing dependencies..." -ForegroundColor Green
& $VenvPython -m pip install --quiet --upgrade pip
& $VenvPython -m pip install --quiet -r (Join-Path $ScriptDir "requirements.txt")

Write-Host "[+] Installing Playwright Chromium..." -ForegroundColor Green
& $VenvPython -m playwright install chromium

# 2. Ensure .env exists with PLMS credentials
$EnvFile = Join-Path $ScriptDir ".env"
if (-not (Test-Path $EnvFile)) {
    Copy-Item (Join-Path $ScriptDir ".env.example") $EnvFile
    Write-Host ""
    Write-Host "!!! PLMS 계정 정보를 입력해주세요: $EnvFile" -ForegroundColor Yellow
    Write-Host "    POSTECH_ID=학번" -ForegroundColor Yellow
    Write-Host "    POSTECH_PW=비밀번호" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "입력 후 이 스크립트를 다시 실행하세요." -ForegroundColor Yellow
    exit 1
}

# 3. Check Google credentials
$CredFile = Join-Path $ScriptDir "credentials\client_secret.json"
if (-not (Test-Path $CredFile)) {
    Write-Host ""
    Write-Host "!!! Google Cloud credentials 파일이 없습니다." -ForegroundColor Yellow
    Write-Host ""
    Write-Host "    1. https://console.cloud.google.com/ 접속" -ForegroundColor Yellow
    Write-Host "    2. Google Calendar API 활성화" -ForegroundColor Yellow
    Write-Host "    3. OAuth 2.0 클라이언트 ID 생성 (데스크톱 앱)" -ForegroundColor Yellow
    Write-Host "    4. JSON 다운로드 후 아래 경로에 저장:" -ForegroundColor Yellow
    Write-Host "       $CredFile" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "자세한 내용은 README.md를 참고하세요." -ForegroundColor Yellow
    exit 1
}

# 4. First-time Google OAuth (opens browser for one-time approval)
$TokenFile = Join-Path $ScriptDir "credentials\token.json"
if (-not (Test-Path $TokenFile)) {
    Write-Host "[+] Google Calendar 권한 인증 중 (브라우저에서 '허용' 클릭)..." -ForegroundColor Green
    $authScript = @"
import sys
sys.path.insert(0, r'$ScriptDir')
from gcal.auth import get_credentials
get_credentials()
print('[+] Google 인증 완료.')
"@
    & $VenvPython -c $authScript
}

# 5. Register Windows Task Scheduler task
Write-Host "[+] 작업 스케줄러 등록 중..." -ForegroundColor Green

Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue

$Action = New-ScheduledTaskAction `
    -Execute $VenvPython `
    -Argument "`"$MainScript`"" `
    -WorkingDirectory $ScriptDir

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
Write-Host "=== 설치 완료! ===" -ForegroundColor Cyan
Write-Host "6시간마다 자동으로 PLMS 과제를 Google Calendar에 동기화합니다."
Write-Host ""
Write-Host "즉시실행:  Start-ScheduledTask -TaskName '$TaskName'"
Write-Host "서비스제거: Unregister-ScheduledTask -TaskName '$TaskName'"
