#!/usr/bin/env bash
# Tonight's Quick Bare-Metal Test: copy to /storage/.config/autostart.sh on a SPARE ROCKNIX SD card
# Keeps your gaming SD card 100% untouched. Stops EmulationStation and starts Gemma Node v10.3.0.
set -euo pipefail
NODE_DIR="/storage/gemma-node"
[ -d "$NODE_DIR" ] || exit 0
systemctl stop emustation 2>/dev/null || killall emulationstation 2>/dev/null || true
bash "$NODE_DIR/arm64-os/setup-usb-gadget-ncm.sh" 2>/dev/null || true
export PATH="$NODE_DIR/bin:$PATH"
nohup python3 "$NODE_DIR/gemma_node_agent.py" --name "ARM64-Linux-Node" --mode offload >/tmp/gemma-node.log 2>&1 &
echo "Gemma Node v10.3.0 started on http://127.0.0.1:8790 (and USB 10.77.0.2:8790)"
