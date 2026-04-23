#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PLIST_SRC="$SCRIPT_DIR/com.plms2calendar.sync.plist"
PLIST_DST="$HOME/Library/LaunchAgents/com.plms2calendar.sync.plist"
VENV_PYTHON="$SCRIPT_DIR/.venv/bin/python3"
MAIN_SCRIPT="$SCRIPT_DIR/main.py"

echo "=== plms2Calendar macOS Setup ==="
echo "Project directory: $SCRIPT_DIR"

# 1. Create virtual environment and install dependencies
if [ ! -f "$VENV_PYTHON" ]; then
    echo "[+] Creating virtual environment..."
    python3 -m venv "$SCRIPT_DIR/.venv"
fi

echo "[+] Installing dependencies..."
"$VENV_PYTHON" -m pip install --quiet --upgrade pip
"$VENV_PYTHON" -m pip install --quiet -r "$SCRIPT_DIR/requirements.txt"

echo "[+] Installing Playwright Chromium..."
"$VENV_PYTHON" -m playwright install chromium

# 2. Ensure .env exists with PLMS credentials
if [ ! -f "$SCRIPT_DIR/.env" ]; then
    cp "$SCRIPT_DIR/.env.example" "$SCRIPT_DIR/.env"
    echo ""
    echo "!!! PLMS 계정 정보를 입력해주세요: $SCRIPT_DIR/.env"
    echo "    POSTECH_ID=학번"
    echo "    POSTECH_PW=비밀번호"
    echo ""
    echo "입력 후 이 스크립트를 다시 실행하세요."
    exit 1
fi

# 3. Check Google credentials
if [ ! -f "$SCRIPT_DIR/credentials/client_secret.json" ]; then
    echo ""
    echo "!!! Google Cloud credentials 파일이 없습니다."
    echo ""
    echo "    1. https://console.cloud.google.com/ 접속"
    echo "    2. Google Calendar API 활성화"
    echo "    3. OAuth 2.0 클라이언트 ID 생성 (데스크톱 앱)"
    echo "    4. JSON 다운로드 후 아래 경로에 저장:"
    echo "       $SCRIPT_DIR/credentials/client_secret.json"
    echo ""
    echo "자세한 내용은 README.md를 참고하세요."
    exit 1
fi

# 4. First-time Google OAuth (opens browser for one-time approval)
if [ ! -f "$SCRIPT_DIR/credentials/token.json" ]; then
    echo "[+] Google Calendar 권한 인증 중 (브라우저에서 '허용' 클릭)..."
    "$VENV_PYTHON" -c "
import sys
sys.path.insert(0, '$SCRIPT_DIR')
from gcal.auth import get_credentials
get_credentials()
print('[+] Google 인증 완료.')
"
fi

# 5. Install launchd plist
echo "[+] launchd 서비스 등록 중..."
mkdir -p "$HOME/Library/LaunchAgents"

sed \
    -e "s|VENV_PYTHON_PLACEHOLDER|$VENV_PYTHON|g" \
    -e "s|SCRIPT_PATH_PLACEHOLDER|$MAIN_SCRIPT|g" \
    -e "s|WORKING_DIR_PLACEHOLDER|$SCRIPT_DIR|g" \
    -e "s|HOME_PLACEHOLDER|$HOME|g" \
    "$PLIST_SRC" > "$PLIST_DST"

launchctl unload "$PLIST_DST" 2>/dev/null || true
launchctl load "$PLIST_DST"

echo ""
echo "=== 설치 완료! ==="
echo "6시간마다 자동으로 PLMS 과제를 Google Calendar에 동기화합니다."
echo ""
echo "로그:     tail -f /tmp/plms2calendar.log"
echo "즉시실행: launchctl start com.plms2calendar.sync"
echo "서비스중지: launchctl unload ~/Library/LaunchAgents/com.plms2calendar.sync.plist"
