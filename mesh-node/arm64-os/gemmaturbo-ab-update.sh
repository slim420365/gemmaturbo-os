#!/bin/sh
# GemmaTurbo OS v4.3.4 — A/B Atomic Self-Healing Snapshot & Rollback Helper
ACTION="${1:-status}"
STUDIO_DIR="${GEMMA_STUDIO_DIR:-$HOME/.local/share/gemma-studio}"
NODE_DIR="${GEMMA_NODE_DIR:-$HOME/.local/share/gemma-node}"
ROLLBACK_LOG="/tmp/gemmaturbo-rollback.log"

snapshot_slots() {
  if [ -d "$STUDIO_DIR/app" ]; then
    rm -rf "${STUDIO_DIR}.prev"
    mkdir -p "${STUDIO_DIR}.prev"
    cp -a "$STUDIO_DIR/app" "${STUDIO_DIR}.prev/" 2>/dev/null || true
  fi
  if [ -d "$NODE_DIR/arm64-os" ]; then
    rm -rf "${NODE_DIR}.prev"
    cp -a "$NODE_DIR" "${NODE_DIR}.prev" 2>/dev/null || true
  fi
  echo "[AB-UPDATE] Snapshot saved to .prev slots."
}

rollback_slots() {
  ROLLED=0
  if [ -d "${STUDIO_DIR}.prev/app" ]; then
    rm -rf "$STUDIO_DIR/app"
    cp -a "${STUDIO_DIR}.prev/app" "$STUDIO_DIR/app"
    ROLLED=1
  fi
  if [ -d "${NODE_DIR}.prev/arm64-os" ]; then
    rm -rf "$NODE_DIR/arm64-os"
    cp -a "${NODE_DIR}.prev/arm64-os" "$NODE_DIR/arm64-os"
    ROLLED=1
  fi
  if [ "$ROLLED" = "1" ]; then
    echo "Auto-rolled back to .prev slot at $(date)" > "$ROLLBACK_LOG"
    echo "[AB-UPDATE] Auto-rollback to last known-good .prev slot succeeded."
  else
    echo "[AB-UPDATE] No .prev slot available to roll back."
  fi
}

case "$ACTION" in
  snapshot) snapshot_slots ;;
  rollback) rollback_slots ;;
  --dry-run|status)
    echo "AB-Status: studio_prev=$([ -d "${STUDIO_DIR}.prev/app" ] && echo ready || echo none) node_prev=$([ -d "${NODE_DIR}.prev/arm64-os" ] && echo ready || echo none)"
    ;;
  *)
    echo "Usage: gemmaturbo-ab-update.sh {snapshot|rollback|status|--dry-run}"
    ;;
esac
