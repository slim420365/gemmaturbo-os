#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="${ROOT_DIR}/app"

CLI_REQ=0
for arg in "$@"; do
  if [[ "$arg" == "--cli" ]]; then CLI_REQ=1; fi
  if [[ "$arg" == "--doctor" ]]; then exec python3 "${ROOT_DIR}/scripts/gemma-doctor.py"; fi
done

# Launch the visual GUI detached so no terminal window lingers in the background
if [[ "${CLI_REQ}" -eq 0 && ( -n "${DISPLAY:-}" || -n "${WAYLAND_DISPLAY:-}" ) && -f "${APP_DIR}/gemma_studio_installer.py" ]] && command -v python3 >/dev/null 2>&1; then
  if python3 -c "import tkinter" >/dev/null 2>&1; then
    nohup python3 "${APP_DIR}/gemma_studio_installer.py" >/tmp/gemma-studio-installer.log 2>&1 </dev/null &
    disown 2>/dev/null || true
    exit 0
  fi
fi

exec bash "${APP_DIR}/scripts/gemma-studio-install.sh" --cli "$@"
