#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${APP_DIR}"
export PYTHONDONTWRITEBYTECODE=1
if [[ -x "${APP_DIR}/venv/bin/python" ]]; then
  exec "${APP_DIR}/venv/bin/python" -O "${APP_DIR}/gemma_studio_app.py"
else
  exec python3 -O "${APP_DIR}/gemma_studio_app.py"
fi
