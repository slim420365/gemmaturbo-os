#!/usr/bin/env bash
# ==============================================================================
# GemmaTurbo OS v6.1.1 — One-Click First-Install & Full Asset Setup (AYN Thor)
# Automatically sets up EVERYTHING on first install:
#   1. Pulls & installs Decky plugins: CSS Loader, Animation Changer, GemmaTurbo Control
#   2. Installs & activates CSS Loader themes (GemmaTurbo-System-UI, Clean-Console-Home)
#   3. Installs & activates GemmaTurbo OS boot & suspend animations in BOTH
#      Animation Changer and Steam uioverrides/movies
#   4. Switches / upgrades to native GemmaTurbo OS v6.1.1 bootc image
#      (ghcr.io/slim420365/gemmaturbo-os:latest) with Studio v12.16.1 + Ollama ARM64
# ==============================================================================
set -euo pipefail

LOG_DIR="$HOME/.local/share/gemma-suite/logs"
mkdir -p "$LOG_DIR"
INSTALL_LOG="$LOG_DIR/install-gemmaturbo-os.log"
exec > >(tee -a "$INSTALL_LOG") 2>&1

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BOOTC_IMAGE="ghcr.io/slim420365/gemmaturbo-os:latest"
HB="$HOME/homebrew"
NO_PAUSE=0
SKIP_BOOTC=0
SKIP_DECKY=0

for arg in "$@"; do
  case "$arg" in
    --no-pause|--ci) NO_PAUSE=1 ;;
    --skip-bootc) SKIP_BOOTC=1 ;;
    --skip-decky) SKIP_DECKY=1 ;;
  esac
done

on_error() {
  local ec=$?
  echo
  echo "[ERROR] Install stopped with exit code $ec."
  echo "        Full install log saved to: $INSTALL_LOG"
  if [[ "$NO_PAUSE" -eq 0 && -t 0 ]]; then
    read -r -p "Press Enter to close..." _
  fi
  exit "$ec"
}
trap on_error ERR

echo "========================================================================"
echo "  GemmaTurbo OS v6.1.1 + Gemma Studio v12.16.1 — First-Install Setup"
echo "  Decky (CSS Loader + Animation Changer) · Boot & Suspend Movies · bootc"
echo "  Log: $INSTALL_LOG"
echo "========================================================================"
echo

# [1/4] Stage Decky plugins (GemmaTurbo Control + live pull CSS Loader & Animation Changer)
echo "[1/4] Installing Decky plugins (CSS Loader, Animation Changer, GemmaTurbo Control)..."
mkdir -p "$HB/plugins" "$HB/themes" "$HB/settings" "$HB/data"
if [[ -d "$SCRIPT_DIR/rootfs/usr/share/decky-plugins/gemmaturbo-control" ]]; then
  rm -rf "$HB/plugins/gemmaturbo-control"
  cp -a "$SCRIPT_DIR/rootfs/usr/share/decky-plugins/gemmaturbo-control" "$HB/plugins/gemmaturbo-control"
fi
if [[ "$SKIP_DECKY" -eq 0 && -f "$SCRIPT_DIR/rootfs/usr/libexec/gemmaturbo/bake-decky-plugins.py" ]]; then
  python3 "$SCRIPT_DIR/rootfs/usr/libexec/gemmaturbo/bake-decky-plugins.py" --dest "$HB/plugins" || echo "[WARN] Online Decky Store pull skipped (offline?)"
fi

# [2/4] Stage & activate CSS Loader themes (GemmaTurbo-System-UI + Clean-Console-Home)
echo "[2/4] Installing & activating CSS Loader themes..."
rm -rf "$HB/themes/Gemma-Active-Theme"
if [[ -d "$SCRIPT_DIR/rootfs/usr/share/gemmaturbo/themes" ]]; then
  for theme in "$SCRIPT_DIR/rootfs/usr/share/gemmaturbo/themes"/*/; do
    [[ -d "$theme" ]] || continue
    tname="$(basename "$theme")"
    rm -rf "$HB/themes/$tname"
    cp -a "$theme" "$HB/themes/$tname"
  done
fi
python3 - "$HB" << 'PYCSS'
import json, sys
from pathlib import Path
hb = Path(sys.argv[1])
for folder in ("GemmaTurbo-System-UI", "Clean-Console-Home"):
    tdir = hb / "themes" / folder
    if tdir.is_dir():
        (tdir / "config_USER.json").write_text(json.dumps({"active": True}, indent=2) + "\n", encoding="utf-8")
css_cfg = hb / "settings" / "SDH-CssLoader" / "config.json"
css_cfg.parent.mkdir(parents=True, exist_ok=True)
if not css_cfg.exists():
    css_cfg.write_text(json.dumps({"enabled": True}, indent=2) + "\n", encoding="utf-8")
PYCSS

# [3/4] Stage & activate GemmaTurbo OS Boot & Suspend Animations
echo "[3/4] Installing & activating GemmaTurbo OS boot & suspend animations..."
ANIM_DIR="$HB/data/Animation Changer/animations/GemmaTurbo-OS"
STEAM_MOVIES="$HOME/.local/share/Steam/config/uioverrides/movies"
mkdir -p "$ANIM_DIR" "$STEAM_MOVIES"
if [[ -f "$SCRIPT_DIR/rootfs/usr/share/gemmaturbo/movies/gemmaturbo_os_boot.webm" ]]; then
  cp -f "$SCRIPT_DIR/rootfs/usr/share/gemmaturbo/movies/gemmaturbo_os_boot.webm" "$ANIM_DIR/deck_startup.webm"
  cp -f "$SCRIPT_DIR/rootfs/usr/share/gemmaturbo/movies/gemmaturbo_os_boot.webm" "$STEAM_MOVIES/deck_startup.webm"
fi
if [[ -f "$SCRIPT_DIR/rootfs/usr/share/gemmaturbo/movies/gemmaturbo_os_close.webm" ]]; then
  cp -f "$SCRIPT_DIR/rootfs/usr/share/gemmaturbo/movies/gemmaturbo_os_close.webm" "$ANIM_DIR/deck_suspend.webm"
  cp -f "$SCRIPT_DIR/rootfs/usr/share/gemmaturbo/movies/gemmaturbo_os_close.webm" "$STEAM_MOVIES/deck_suspend.webm"
fi
python3 - "$HB" << 'PYANIM'
import json, sys
from pathlib import Path
hb = Path(sys.argv[1])
anim_cfg = hb / "settings" / "Animation Changer" / "config.json"
anim_cfg.parent.mkdir(parents=True, exist_ok=True)
data = {
    "boot": "GemmaTurbo-OS",
    "suspend": "GemmaTurbo-OS",
    "shuffle": False,
    "custom_animations": [
        {
            "id": "GemmaTurbo-OS-boot",
            "name": "GemmaTurbo OS Boot",
            "target": "boot",
            "path": str(hb / "data" / "Animation Changer" / "animations" / "GemmaTurbo-OS" / "deck_startup.webm"),
        },
        {
            "id": "GemmaTurbo-OS-suspend",
            "name": "GemmaTurbo OS Suspend",
            "target": "suspend",
            "path": str(hb / "data" / "Animation Changer" / "animations" / "GemmaTurbo-OS" / "deck_suspend.webm"),
        },
    ],
}
anim_cfg.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
PYANIM

# Scrub any legacy third-party updater/welcome shortcuts so only GemmaTurbo Updater remains
rm -f "$HOME/Desktop"/*[Aa]rmada*[Uu]pdate*.desktop \
      "$HOME/Desktop"/*[Aa]rmada*[Uu]pgrade*.desktop \
      "$HOME/.local/share/applications"/*[Aa]rmada*[Uu]pdate*.desktop \
      "$HOME/.local/share/applications"/*[Aa]rmada*[Ww]elcome*.desktop \
      "$HOME/.config/autostart"/*[Aa]rmada*[Uu]pdate*.desktop \
      "$HOME/.config/autostart"/*[Aa]rmada*[Ww]elcome*.desktop \
      "$HOME/.config/autostart"/*[Aa]rmada*[Ss]etup*.desktop 2>/dev/null || true

# [4/4] Switch / upgrade native bootc OS image (when running on a bootc ARM64 system)
if [[ "$SKIP_BOOTC" -eq 0 ]] && command -v bootc >/dev/null 2>&1; then
  echo "[4/4] Deploying native GemmaTurbo OS v6.1.1 bootc image ($BOOTC_IMAGE)..."
  if sudo /usr/bin/bootc status 2>/dev/null | grep -qi "gemmaturbo-os"; then
    sudo /usr/bin/bootc upgrade
  else
    sudo /usr/bin/bootc switch "$BOOTC_IMAGE"
  fi
  echo
  echo "========================================================================"
  echo "  GemmaTurbo OS v6.1.1 STAGED! Reboot your AYN Thor to complete."
  echo "  - CSS Loader + Animation Changer + GemmaTurbo Control installed"
  echo "  - GemmaTurbo OS Boot & Suspend animations active"
  echo "  - Frameless Bottom AI Deck + Gemma Studio v12.16.1 ready on reboot"
  echo "========================================================================"
else
  echo "[4/4] Skipping bootc image switch (--skip-bootc or bootc not present)."
  echo "      Decky plugins, CSS Loader themes & Boot/Suspend animations are installed."
fi

if [[ "$NO_PAUSE" -eq 0 && -t 0 ]]; then
  read -r -p "Press Enter to close this window..." _
fi
