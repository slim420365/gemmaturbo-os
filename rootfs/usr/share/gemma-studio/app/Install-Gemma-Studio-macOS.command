#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
APP_DIR="${ROOT_DIR}/app"

echo "========================================================"
echo "  Gemma Suite v12.3.4 — macOS Installer & Setup Utility"
echo "========================================================"

if ! command -v python3 >/dev/null 2>&1; then
  echo "[ERR] python3 not found."
  if command -v brew >/dev/null 2>&1; then
    echo "      Run: brew install python"
  else
    echo "      Install Python 3 from https://www.python.org/downloads/macos/ or install Homebrew first."
  fi
  exit 1
fi

PY_VER=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
echo "[ok] Detected Python ${PY_VER}"

if [ ! -d "${APP_DIR}/.venv" ]; then
  echo "[1/3] Creating Python virtual environment in app/.venv..."
  python3 -m venv "${APP_DIR}/.venv"
fi

echo "[2/3] Installing/updating Gemma Studio dependencies..."
"${APP_DIR}/.venv/bin/pip" install --upgrade pip --quiet
"${APP_DIR}/.venv/bin/pip" install -r "${APP_DIR}/requirements.txt" --quiet

DESKTOP_SHORTCUT="${HOME}/Desktop/Gemma Studio.command"
if [ -d "${HOME}/Desktop" ] && [ -f "${ROOT_DIR}/Launch-Gemma-Studio-macOS.command" ]; then
  ln -sf "${ROOT_DIR}/Launch-Gemma-Studio-macOS.command" "${DESKTOP_SHORTCUT}" 2>/dev/null || true
  chmod +x "${ROOT_DIR}/Launch-Gemma-Studio-macOS.command" 2>/dev/null || true
  echo "[3/3] Created Desktop shortcut: ${DESKTOP_SHORTCUT}"
else
  echo "[3/3] Ready to launch via Launch-Gemma-Studio-macOS.command"
fi

if [[ "${1:-}" == "--autostart" ]]; then
  PLIST="${HOME}/Library/LaunchAgents/com.gemmasuite.studio.plist"
  mkdir -p "${HOME}/Library/LaunchAgents"
  cat > "${PLIST}" <<PLIST_EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.gemmasuite.studio</string>
  <key>ProgramArguments</key><array>
    <string>${APP_DIR}/.venv/bin/python3</string>
    <string>${APP_DIR}/gemma_studio_app.py</string>
  </array>
  <key>WorkingDirectory</key><string>${ROOT_DIR}</string>
  <key>RunAtLoad</key><true/>
</dict></plist>
PLIST_EOF
  launchctl unload "${PLIST}" >/dev/null 2>&1 || true
  launchctl load "${PLIST}" >/dev/null 2>&1 || true
  echo "[ok] Installed LaunchAgent auto-start: ${PLIST}"
fi

echo ""
echo "[ok] Gemma Studio v12.3.4 is ready on macOS!"
echo "     Double-click Launch-Gemma-Studio-macOS.command (or Desktop shortcut) to start."
echo "     Tip: Pass --autostart to enable login auto-start via LaunchAgent."

"${APP_DIR}/.venv/bin/python" "${ROOT_DIR}/scripts/gemma-doctor.py" || true
