#!/usr/bin/env bash
# GemmaTurbo OS Builder v10.3.0 (Alpine / postmarketOS ARM64)
# Works for generic ARM64 Linux or ANY postmarketOS-supported unlocked Android device!
# Usage:
#   ./build-postmarketos-node.sh generic arm64 /dev/sdX              (headless compute node, ~150 MB RAM)
#   ./build-postmarketos-node.sh generic arm64 /dev/sdX --appliance  (+ cage OLED kiosk UI, ~250 MB RAM)
set -euo pipefail

DEVICE_VENDOR="${1:-generic}"
DEVICE_CODENAME="${2:-arm64}"
SDCARD_DEV="${3:-}"
EXTRA_FLAG="${4:-}"

PKGS="python3,mesa-vulkan-freedreno,vulkan-loader,tailscale,avahi,avahi-tools,cmake,clang,git"
if [ "$EXTRA_FLAG" = "--appliance" ]; then
  PKGS="${PKGS},cage,chromium,ttf-dejavu"
fi

echo "============================================================"
echo "  GemmaTurbo OS Builder v10.3.0 (Alpine / postmarketOS)"
echo "  Target: ${DEVICE_VENDOR}-${DEVICE_CODENAME} | Mode: ${EXTRA_FLAG:-headless}"
echo "============================================================"

if ! command -v pmbootstrap >/dev/null 2>&1; then
  echo "Installing pmbootstrap..."
  python3 -m pip install --user pmbootstrap
fi

if [ -z "$SDCARD_DEV" ]; then
  echo "Run 'pmbootstrap init' once (channel=edge, vendor=$DEVICE_VENDOR, codename=$DEVICE_CODENAME, UI=console)."
  echo "Then re-run with your verified microSD path from lsblk:"
  echo "  ./build-postmarketos-node.sh $DEVICE_VENDOR $DEVICE_CODENAME /dev/sdX --appliance"
  exit 0
fi

echo "Flashing to $SDCARD_DEV with packages: $PKGS"
pmbootstrap install --sdcard="$SDCARD_DEV" --add="$PKGS"
echo ""
echo "Flashed cleanly! Next, mount the SD card root partition and:"
echo "  1. Copy gemma-node/ to /opt/gemma-node/"
echo "  2. Copy gemma-node/arm64-os/gemma-appliance.start to /etc/local.d/gemma-appliance.start && chmod +x"
echo "  3. Enable OpenRC local service on first boot: rc-update add local default"
