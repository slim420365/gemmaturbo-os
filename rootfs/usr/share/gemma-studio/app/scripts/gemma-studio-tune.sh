#!/usr/bin/env bash
set -euo pipefail

# Applies the verified 16 GB RAM / Fedora Ollama systemd drop-in:
#   OLLAMA_MAX_LOADED_MODELS=1
#   OLLAMA_NUM_PARALLEL=1
#   OLLAMA_FLASH_ATTENTION=1
#   OLLAMA_KV_CACHE_TYPE=q8_0
#   OLLAMA_KEEP_ALIVE=-1

DROPIN_DIR="/etc/systemd/system/ollama.service.d"
DROPIN_FILE="${DROPIN_DIR}/gemma-studio-hw.conf"

APPLY_CMD='mkdir -p "'"${DROPIN_DIR}"'" && cat > "'"${DROPIN_FILE}"'" <<'\''CONF'\''
[Service]
Environment="OLLAMA_MAX_LOADED_MODELS=1"
Environment="OLLAMA_NUM_PARALLEL=1"
Environment="OLLAMA_FLASH_ATTENTION=1"
Environment="OLLAMA_KV_CACHE_TYPE=q8_0"
Environment="OLLAMA_KEEP_ALIVE=-1"
CONF
systemctl daemon-reload
systemctl restart ollama.service'

echo "Applying hardware-optimized Ollama systemd drop-in (${DROPIN_FILE})..."

if [[ "${EUID}" -eq 0 ]]; then
  bash -c "${APPLY_CMD}"
elif [[ ( -n "${GEMMA_GUI_INSTALL:-}" || -n "${DISPLAY:-}" || -n "${WAYLAND_DISPLAY:-}" ) ]] && command -v pkexec >/dev/null 2>&1; then
  echo "Requesting administrator authorization via GNOME dialog..."
  if ! pkexec bash -c "${APPLY_CMD}"; then
    echo "⚠ Ollama hardware tuning was canceled or not authorized (Gemma Studio itself is still installed & ready)."
    exit 0
  fi
elif [[ -t 0 ]] && command -v sudo >/dev/null 2>&1; then
  sudo bash -c "${APPLY_CMD}"
else
  echo "⚠ Skipping Ollama hardware tuning (no graphical pkexec or interactive TTY available)."
  exit 0
fi

echo "✓ Ollama tuned and restarted! Active overrides:"
systemctl show ollama.service -p Environment --no-pager 2>/dev/null || true
