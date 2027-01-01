#!/bin/sh
# Gemma Suite v10.3.0 — AYN Thor Suspend / Resume Hook (POSIX)
# Install at: /lib/systemd/system-sleep/99-gemma-thor (or /etc/elogind/system-sleep/99-gemma-thor)
PHASE="${1:-post}"
STUDIO_URL="${GEMMA_STUDIO_URL:-http://127.0.0.1:8420}"
NODE_DIR="${GEMMA_NODE_DIR:-$HOME/.local/share/gemma-node}"
CFG_PY="$NODE_DIR/arm64-os/thor-config.py"

case "$PHASE" in
  pre)
    curl -fsS -m 2 -X POST "$STUDIO_URL/api/egpu/safe-undock" >/dev/null 2>&1 || true
    if command -v ollama >/dev/null 2>&1; then
      for m in $(ollama ps 2>/dev/null | awk 'NR>1 {print $1}'); do
        ollama stop "$m" >/dev/null 2>&1 || true
      done
    fi
    sync
    ;;
  post)
    if [ -r /sys/devices/system/cpu/cpu7/cpufreq/scaling_governor ]; then
      MODE="game"
      if [ -f "$CFG_PY" ] && command -v python3 >/dev/null 2>&1; then
        MODE="$(python3 "$CFG_PY" get last_mode game 2>/dev/null || echo game)"
      fi
      GOV="schedutil"
      [ "$MODE" = "turbo" ] || [ "$MODE" = "ai" ] && GOV="performance"
      for f in /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor; do
        [ -w "$f" ] && echo "$GOV" > "$f" 2>/dev/null || true
      done
    fi
    ;;
esac
exit 0
