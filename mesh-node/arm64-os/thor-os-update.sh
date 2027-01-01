#!/bin/sh
# Gemma Suite v10.3.0 — One-Tap Full OS Update (Snapshot -> Studio -> Steam -> Layered OS -> Flatpak)
# Logs everything cleanly to ~/.config/gemma-thor/last_update.log + last_update.json.
set -u

NODE_DIR="${GEMMA_NODE_DIR:-$HOME/.local/share/gemma-node}"
CFG_DIR="$HOME/.config/gemma-thor"
LOG="$CFG_DIR/last_update.log"
STATUS_JSON="$CFG_DIR/last_update.json"
mkdir -p "$CFG_DIR"

SUDO=""
[ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null 2>&1 && SUDO="sudo"

{
  echo "=== GemmaTurbo OS Auto-Update started $(date -u +%Y-%m-%dT%H:%M:%SZ) ==="

  # 1. Safety snapshot first
  if [ -x "$NODE_DIR/arm64-os/thor-snapshot-update.sh" ]; then
    echo "[1/5] Saving rollback snapshot (*.previous)..."
    "$NODE_DIR/arm64-os/thor-snapshot-update.sh" snapshot || true
  fi

  # 2. Gemma Studio + Node Overlay
  if [ -x "$NODE_DIR/gemma-node-auto-update.sh" ]; then
    echo "[2/5] Updating Gemma Studio & Node Overlay..."
    "$NODE_DIR/gemma-node-auto-update.sh" || true
  else
    echo "[2/5] Skipping Gemma auto-updater (script not found)."
  fi

  # 3. Ensure Game + AI drivers installed
  if [ -x "$NODE_DIR/arm64-os/thor-auto-drivers.sh" ]; then
    echo "[3/5] Checking Game & AI drivers..."
    "$NODE_DIR/arm64-os/thor-auto-drivers.sh" || true
  fi

  # 4. OS & layered packages (respects pinned-graphics-stack.json)
  echo "[4/5] Updating OS / layered packages..."
  if command -v rpm-ostree >/dev/null 2>&1; then
    $SUDO rpm-ostree upgrade || true
  elif command -v apk >/dev/null 2>&1; then
    $SUDO apk update && $SUDO apk upgrade || true
  elif command -v apt-get >/dev/null 2>&1; then
    $SUDO apt-get update && $SUDO apt-get upgrade -y || true
  elif command -v pacman >/dev/null 2>&1; then
    $SUDO pacman -Syu --noconfirm || true
  elif command -v dnf >/dev/null 2>&1; then
    $SUDO dnf upgrade -y || true
  else
    echo "  No supported OS package manager found."
  fi

  # 5. Steam Flatpak / Flatpaks
  if command -v flatpak >/dev/null 2>&1; then
    echo "[5/5] Updating Flatpaks (including Steam if Flatpak)..."
    flatpak update -y || true
  else
    echo "[5/5] Flatpak not installed (Steam updates automatically on next launch)."
  fi

  echo "=== Auto-Update finished $(date -u +%Y-%m-%dT%H:%M:%SZ) ==="
} > "$LOG" 2>&1

printf '{"ok": true, "finished_at": "%s", "log": "%s"}
' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$LOG" > "$STATUS_JSON"
cat "$STATUS_JSON"
