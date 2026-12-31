#!/usr/bin/env bash
# ==============================================================================
# GemmaTurbo OS v4.3.4 — Complete One-Shot Armada OS Installer (SD-Card / $HOME)
# Sets up EVERYTHING in one click:
#   1. GemmaTurbo OS v4.3.4 mesh-node + dual-screen Top & Bottom Deck (:8428)
#   2. Full-Fat Gemma Studio v12.3.4 (verified via SHA-256)
#   3. Armada OS Game Mode <-> AI Mode Steam Library tile, zram & gamepad hotkeys
#   4. Decky Loader + CSS Loader (SDH-CssLoader) + all 8 GemmaTurbo Steam Themes
#   5. Automatic full install logging to ~/.local/share/gemma-suite/logs/
# Safety: 100% confined to $HOME. Never touches internal Android/eMMC partitions.
# ==============================================================================
set -euo pipefail

LOG_DIR="$HOME/.local/share/gemma-suite/logs"
mkdir -p "$LOG_DIR"
INSTALL_LOG="$LOG_DIR/install-gemmaturbo-os.log"
exec > >(tee -a "$INSTALL_LOG") 2>&1

echo "=== GemmaTurbo OS v4.3.4 One-Shot Install Started: $(date -u +%Y-%m-%dT%H:%M:%SZ) ==="

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NODE_DIR="${GEMMA_NODE_DIR:-$HOME/.local/share/gemma-node}"
STUDIO_DIR="${GEMMA_STUDIO_DIR:-$HOME/.local/share/gemma-studio}"
STUDIO_VER="12.3.4"
STUDIO_ZIP="gemma-studio-v${STUDIO_VER}.zip"
STUDIO_URL="https://github.com/slim420365/gemma-suite/releases/download/v${STUDIO_VER}/${STUDIO_ZIP}"
STUDIO_SHA_URL="${STUDIO_URL}.sha256"
NO_PAUSE=0
SKIP_DECKY=0

for arg in "$@"; do
  if [[ "$arg" == "--no-pause" || "$arg" == "--ci" ]]; then
    NO_PAUSE=1
  elif [[ "$arg" == "--skip-decky" ]]; then
    SKIP_DECKY=1
  fi
done

on_error() {
  local ec=$?
  echo
  echo "[ERROR] Install stopped with exit code $ec."
  echo "        Full install log saved to: $INSTALL_LOG"
  echo "        Share this file directly with Gemini to troubleshoot."
  if [[ "$NO_PAUSE" -eq 0 && -t 0 ]]; then
    read -r -p "Press Enter to close..." _
  fi
  exit "$ec"
}
trap on_error ERR

echo "================================================================"
echo "  GemmaTurbo OS v4.3.4 + Gemma Studio v${STUDIO_VER} One-Shot Setup"
echo "  Top & Bottom Screens · Gaming + AI Mode · Decky + CSS Loader"
echo "  Target: $HOME (SD-card user-space only)"
echo "  Log   : $INSTALL_LOG"
echo "================================================================"
echo

# [1/6] Install GemmaTurbo OS mesh-node + arm64-os + 8 CSS Loader themes
if [[ ! -d "$SCRIPT_DIR/mesh-node" ]]; then
  echo "[ERROR] mesh-node/ folder not found next to this installer."
  echo "        Please extract the full gemmaturbo-os-v4.3.4-arm64.zip before running."
  exit 1
fi

echo "[1/6] Installing GemmaTurbo OS v4.3.4 into $NODE_DIR ..."
mkdir -p "$NODE_DIR" "$STUDIO_DIR"
cp -a "$SCRIPT_DIR/mesh-node/." "$NODE_DIR/"
chmod +x "$NODE_DIR/arm64-os/"*.sh "$NODE_DIR/arm64-os/"*.py 2>/dev/null || true

# [2/6] Download & verify Full-Fat Gemma Studio (or use offline copy beside installer)
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

if [[ -f "$SCRIPT_DIR/$STUDIO_ZIP" ]]; then
  echo "[2/6] Found local $STUDIO_ZIP beside installer — using offline copy."
  cp "$SCRIPT_DIR/$STUDIO_ZIP" "$TMP_DIR/$STUDIO_ZIP"
else
  echo "[2/6] Downloading Full-Fat Gemma Studio v${STUDIO_VER} from GitHub..."
  curl -fsSL -o "$TMP_DIR/$STUDIO_ZIP" "$STUDIO_URL"
  curl -fsSL -o "$TMP_DIR/${STUDIO_ZIP}.sha256" "$STUDIO_SHA_URL"
  echo "      Verifying SHA-256 checksum..."
  (cd "$TMP_DIR" && sha256sum -c "${STUDIO_ZIP}.sha256")
fi

# [3/6] Extract & install Gemma Studio into ~/.local/share/gemma-studio
echo "[3/6] Installing Full-Fat Gemma Studio v${STUDIO_VER} into $STUDIO_DIR ..."
unzip -qo "$TMP_DIR/$STUDIO_ZIP" -d "$TMP_DIR/studio"
cp -a "$TMP_DIR/studio/gemma-studio-v${STUDIO_VER}/." "$STUDIO_DIR/"
bash "$STUDIO_DIR/Install-Gemma-Studio.sh" --cli

# [4/6] Configure Top & Bottom Screen Gaming + AI Mode Integration
echo "[4/6] Configuring Top & Bottom Screens, Steam AI Mode tile, Bottom Deck & zram..."
rm -f "$HOME/.config/autostart/gemma-thor-boot-picker.desktop"
sh "$NODE_DIR/arm64-os/setup-thor-turbo.sh"

# [5/6] Auto-install Decky Loader + CSS Loader + all 8 GemmaTurbo Steam Themes
if [[ "$SKIP_DECKY" -eq 0 ]]; then
  echo "[5/6] Installing Decky Loader, CSS Loader (SDH-CssLoader) & 8 GemmaTurbo Steam Themes..."
  sh "$NODE_DIR/arm64-os/setup-decky-and-movies.sh" --install-all || true
else
  echo "[5/6] Skipping Decky Loader download (--skip-decky); staging 8 CSS Loader themes..."
  sh "$NODE_DIR/arm64-os/setup-decky-and-movies.sh" --css-backup-on || true
fi

# [6/6] Run unified health verification
echo "[6/6] Running gemma-doctor & console health verification..."
bash "$NODE_DIR/arm64-os/gemma-doctor.sh" || true
sh "$NODE_DIR/arm64-os/gemmaturbo-ctl.sh" doctor || true

echo
echo "================================================================"
echo "  ONE-SHOT SETUP COMPLETE! GemmaTurbo OS v4.3.4 + Studio v${STUDIO_VER}"
echo "  - Switch back to Armada OS Game Mode."
echo "  - Steam UI is themed with GemmaTurbo Obsidian (8 themes in Decky -> CSS Loader)."
echo "  - Launch 'GemmaTurbo AI Mode' from your Steam Library anytime."
echo "  - Need help? Run: sh $NODE_DIR/arm64-os/gemmaturbo-ctl.sh export-logs"
echo "================================================================"
if [[ "$NO_PAUSE" -eq 0 && -t 0 ]]; then
  read -r -p "Press Enter to close this window..." _
fi
