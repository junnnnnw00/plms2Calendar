#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PLIST_SRC="$SCRIPT_DIR/com.plms2calendar.sync.plist"
PLIST_DST="$HOME/Library/LaunchAgents/com.plms2calendar.sync.plist"
VENV_PYTHON="$SCRIPT_DIR/.venv/bin/python3"
MAIN_SCRIPT="$SCRIPT_DIR/main.py"

echo "=== plms2Calendar macOS Setup ==="
echo "Project directory: $SCRIPT_DIR"

# 1. Create and activate virtual environment
if [ ! -f "$VENV_PYTHON" ]; then
    echo "[+] Creating virtual environment..."
    python3 -m venv "$SCRIPT_DIR/.venv"
fi

echo "[+] Installing dependencies..."
"$VENV_PYTHON" -m pip install --quiet --upgrade pip
"$VENV_PYTHON" -m pip install --quiet -r "$SCRIPT_DIR/requirements.txt"

echo "[+] Installing Playwright Chromium..."
"$VENV_PYTHON" -m playwright install chromium

# 2. Ensure .env exists
if [ ! -f "$SCRIPT_DIR/.env" ]; then
    cp "$SCRIPT_DIR/.env.example" "$SCRIPT_DIR/.env"
    echo ""
    echo "!!! IMPORTANT: Edit $SCRIPT_DIR/.env and fill in your POSTECH ID/PW and Google Calendar settings."
    echo "Then run this script again."
    exit 1
fi

# 3. Check Google credentials
if [ ! -f "$SCRIPT_DIR/credentials/client_secret.json" ]; then
    echo ""
    echo "!!! IMPORTANT: Place your Google OAuth2 credentials at:"
    echo "    $SCRIPT_DIR/credentials/client_secret.json"
    echo "See README.md for instructions on creating Google Cloud credentials."
    exit 1
fi

# 4. First-time Google OAuth (opens browser)
if [ ! -f "$SCRIPT_DIR/credentials/token.json" ]; then
    echo "[+] Performing first-time Google OAuth2 authorization (browser will open)..."
    "$VENV_PYTHON" -c "
from pathlib import Path
import sys
sys.path.insert(0, '$SCRIPT_DIR')
from gcal.auth import get_credentials
get_credentials()
print('[+] Google authorization successful.')
"
fi

# 5. Install launchd plist
echo "[+] Installing launchd agent..."

# Replace placeholders in plist
sed \
    -e "s|VENV_PYTHON_PLACEHOLDER|$VENV_PYTHON|g" \
    -e "s|SCRIPT_PATH_PLACEHOLDER|$MAIN_SCRIPT|g" \
    -e "s|WORKING_DIR_PLACEHOLDER|$SCRIPT_DIR|g" \
    -e "s|HOME_PLACEHOLDER|$HOME|g" \
    "$PLIST_SRC" > "$PLIST_DST"

# Unload existing agent if running
launchctl unload "$PLIST_DST" 2>/dev/null || true

# Load the new agent
launchctl load "$PLIST_DST"

echo ""
echo "=== Setup complete! ==="
echo "The sync will run every 6 hours automatically."
echo "Logs: /tmp/plms2calendar.log"
echo "Errors: /tmp/plms2calendar.err"
echo ""
echo "Useful commands:"
echo "  View logs:    tail -f /tmp/plms2calendar.log"
echo "  Run now:      launchctl start com.plms2calendar.sync"
echo "  Stop service: launchctl unload ~/Library/LaunchAgents/com.plms2calendar.sync.plist"
echo "  Run manually: $VENV_PYTHON $MAIN_SCRIPT"
