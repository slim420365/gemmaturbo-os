#!/bin/sh
# Gemma Suite v10.3.0 — One-Tap Update & Rollback Snapshot Manager (SD-Card Only)
# Keeps ONE previous working snapshot beside current for instant zero-terminal recovery.
# Usage:
#   thor-snapshot-update.sh snapshot   # Save current working gemma-node & gemma-studio
#   thor-snapshot-update.sh rollback   # Restore previous working snapshot immediately
#   thor-snapshot-update.sh update     # Snapshot current -> run auto-updater
set -eu

BASE="$HOME/.local/share"
NODE_CUR="$BASE/gemma-node"
NODE_PREV="$BASE/gemma-node.previous"
STUDIO_CUR="$BASE/gemma-studio"
STUDIO_PREV="$BASE/gemma-studio.previous"

do_snapshot() {
  if [ -d "$NODE_CUR" ]; then
    rm -rf "$NODE_PREV"
    cp -a "$NODE_CUR" "$NODE_PREV"
  fi
  if [ -d "$STUDIO_CUR" ]; then
    rm -rf "$STUDIO_PREV"
    cp -a "$STUDIO_CUR" "$STUDIO_PREV"
  fi
  echo "[OK] Snapshot saved (*.previous)."
}

do_rollback() {
  if [ ! -d "$NODE_PREV" ] && [ ! -d "$STUDIO_PREV" ]; then
    echo "[WARN] No previous snapshot found."
    exit 1
  fi
  if [ -d "$NODE_PREV" ]; then
    rm -rf "$NODE_CUR"
    mv "$NODE_PREV" "$NODE_CUR"
  fi
  if [ -d "$STUDIO_PREV" ]; then
    rm -rf "$STUDIO_CUR"
    mv "$STUDIO_PREV" "$STUDIO_CUR"
  fi
  echo "[OK] Rolled back to previous working snapshot!"
}

case "${1:-snapshot}" in
  snapshot) do_snapshot ;;
  rollback) do_rollback ;;
  update)
    do_snapshot
    if [ -x "$NODE_CUR/gemma-node-auto-update.sh" ]; then
      "$NODE_CUR/gemma-node-auto-update.sh"
    else
      echo "[WARN] Auto-updater not found; snapshot preserved."
    fi
    ;;
  *)
    echo "Usage: thor-snapshot-update.sh {snapshot|rollback|update}"
    exit 1
    ;;
esac
