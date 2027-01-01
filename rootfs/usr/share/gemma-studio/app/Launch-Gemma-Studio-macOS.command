#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -d "app/.venv" ]; then
  echo "Setting up Gemma Studio Python environment for macOS..."
  python3 -m venv app/.venv
  app/.venv/bin/pip install --upgrade pip --quiet
  app/.venv/bin/pip install -r app/requirements.txt
fi
exec app/.venv/bin/python3 app/gemma_studio_app.py
