#!/usr/bin/env bash
# Gemma Suite v10.3.0 — E-Waste Node Minimal Headless Bootstrap Mode
# Turns any retired 4-8 GB laptop, desktop, or ARM64 board into a headless Gemma compute node.
# Usage:
#   bash setup-ewaste-node.sh <HOST_IP:8420> <6_DIGIT_PAIR_CODE>
#
# Safe, OS-neutral, text-only — does not touch personal files or desktop environments.
# Linux is primary; includes safe macOS/BSD fallbacks.

HOST="${1:-}"
CODE="${2:-}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "========================================================"
echo "  Gemma Suite v10.3.0 — E-Waste Headless Node Bootstrap"
echo "========================================================"

if ! command -v python3 >/dev/null 2>&1; then
  echo "[ERR] python3 is required. Install python3 first (e.g. apt/dnf/brew/pkg install python3)."
  exit 1
fi

RAM_MB="0"
if [ -r /proc/meminfo ]; then
  RAM_MB=$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo 2>/dev/null || echo "0")
elif command -v sysctl >/dev/null 2>&1; then
  BYTES=$(sysctl -n hw.memsize 2>/dev/null || echo "0")
  if [ "$BYTES" -gt 0 ] 2>/dev/null; then
    RAM_MB=$((BYTES / 1024 / 1024))
  fi
fi
echo "[info] Detected RAM: ${RAM_MB} MB"

echo "[info] Checking thermal sensors..."
FOUND_THERM=0
for z in /sys/class/thermal/thermal_zone*/temp; do
  if [ -r "$z" ]; then
    RAW=$(cat "$z" 2>/dev/null || echo "")
    if [ -n "$RAW" ]; then
      echo "       $z -> $((RAW / 1000)) C"
      FOUND_THERM=1
      break
    fi
  fi
done
if [ "$FOUND_THERM" -eq 0 ] && command -v pmset >/dev/null 2>&1; then
  THERM_LINE=$(pmset -g therm 2>/dev/null | head -n 3 | tr '\n' ' ' || true)
  [ -n "$THERM_LINE" ] && echo "       macOS pmset therm -> $THERM_LINE"
  FOUND_THERM=1
fi
[ "$FOUND_THERM" -eq 0 ] && echo "       No direct thermal sensor exposed (safe fallback active)."

if [ -n "$HOST" ] && [ -n "$CODE" ]; then
  echo "[info] Joining Gemma Studio host $HOST with pairing code..."
  exec python3 "$SCRIPT_DIR/gemma_node_agent.py" --join "$HOST" --code "$CODE"
else
  echo "[ok] Node ready! Start & pair anytime with:"
  echo "     python3 $SCRIPT_DIR/gemma_node_agent.py --join <HOST_IP:8420> --code <6_DIGIT_CODE>"
  echo "     (Or run: bash $SCRIPT_DIR/Launch-Node-Linux.sh  |  macOS: $SCRIPT_DIR/Launch-Node-macOS.command)"
fi
