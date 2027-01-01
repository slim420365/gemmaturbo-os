#!/bin/sh
# GemmaTurbo OS v4.3.4 — Zero-Touch USB-C "Dock & Pool" Handler
ACTION="${1:-dock}"
NODE_DIR="${GEMMA_NODE_DIR:-$HOME/.local/share/gemma-node}"
CTL="$NODE_DIR/arm64-os/gemmaturbo-ctl.sh"
DOCK_FLAG="/tmp/gemmaturbo-usb-docked"

is_lid_closed() {
  for p in /proc/acpi/button/lid/*/state; do
    if [ -r "$p" ] && grep -qi "closed" "$p" 2>/dev/null; then
      return 0
    fi
  done
  return 1
}

case "$ACTION" in
  dock)
    date +%s > "$DOCK_FLAG"
    if is_lid_closed; then
      echo "[Dock&Pool] USB-C link up + lid closed -> entering Clamshell Accelerator Mode."
      [ -x "$CTL" ] && sh "$CTL" accelerator >/tmp/gemmaturbo-dock.log 2>&1 &
    else
      echo "[Dock&Pool] USB-C link up (10.88.0.2) -> ready for wired delta sync & Clamshell Accelerator."
    fi
    ;;
  status|--dry-run)
    echo "Dock-Status: docked=$([ -f "$DOCK_FLAG" ] && echo yes || echo no) lid_closed=$(is_lid_closed && echo yes || echo no)"
    ;;
  *)
    echo "Usage: thor-usb-dock-handler.sh {dock|status|--dry-run}"
    ;;
esac
