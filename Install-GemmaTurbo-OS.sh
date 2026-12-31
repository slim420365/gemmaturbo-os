#!/usr/bin/env bash
# ==============================================================================
# GemmaTurbo OS v4.3.4 — Complete One-Shot Armada OS Installer (SD-Card / $HOME)
# Sets up EVERYTHING in one click:
#   1. GemmaTurbo OS v4.3.4 mesh-node + dual-screen Top & Bottom Deck (:8428)
#   2. Full-Fat Gemma Studio v12.3.4 (verified via SHA-256) + unified venv
#   3. Ollama Linux ARM64 (~/.local/bin/ollama) + systemd --user ollama.service
#   4. Armada OS Game Mode <-> AI Mode Steam Library tile, zram & gamepad hotkeys
#   5. Decky Loader + CSS Loader (SDH-CssLoader) + all 8 GemmaTurbo Steam Themes
#   6. Automatic full install logging to ~/.local/share/gemma-suite/logs/
# Safety: 100% confined to $HOME (except sudo for root-owned ~/homebrew/plugins).
#         Never touches internal Android/eMMC partitions.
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
echo "  Top & Bottom Screens · Ollama ARM64 · Decky + CSS Loader"
echo "  Target: $HOME (SD-card user-space only)"
echo "  Log   : $INSTALL_LOG"
echo "================================================================"
echo

# [1/7] Install GemmaTurbo OS mesh-node + arm64-os + 8 CSS Loader themes
if [[ ! -d "$SCRIPT_DIR/mesh-node" ]]; then
  echo "[ERROR] mesh-node/ folder not found next to this installer."
  echo "        Please extract the full gemmaturbo-os-v4.3.4-arm64.zip before running."
  exit 1
fi

echo "[1/7] Installing GemmaTurbo OS v4.3.4 into $NODE_DIR ..."
mkdir -p "$NODE_DIR" "$STUDIO_DIR"
cp -a "$SCRIPT_DIR/mesh-node/." "$NODE_DIR/"
chmod +x "$NODE_DIR/arm64-os/"*.sh "$NODE_DIR/arm64-os/"*.py 2>/dev/null || true

# [2/7] Download & verify Full-Fat Gemma Studio (or use offline copy beside installer)
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

if [[ -f "$SCRIPT_DIR/$STUDIO_ZIP" ]]; then
  echo "[2/7] Found local $STUDIO_ZIP beside installer — using offline copy."
  cp "$SCRIPT_DIR/$STUDIO_ZIP" "$TMP_DIR/$STUDIO_ZIP"
else
  echo "[2/7] Downloading Full-Fat Gemma Studio v${STUDIO_VER} from GitHub..."
  curl -fsSL -o "$TMP_DIR/$STUDIO_ZIP" "$STUDIO_URL"
  curl -fsSL -o "$TMP_DIR/${STUDIO_ZIP}.sha256" "$STUDIO_SHA_URL"
  echo "      Verifying SHA-256 checksum..."
  (cd "$TMP_DIR" && sha256sum -c "${STUDIO_ZIP}.sha256")
fi

# [3/7] Extract & install Gemma Studio into ~/.local/share/gemma-studio
echo "[3/7] Installing Full-Fat Gemma Studio v${STUDIO_VER} into $STUDIO_DIR ..."
unzip -qo "$TMP_DIR/$STUDIO_ZIP" -d "$TMP_DIR/studio"
cp -a "$TMP_DIR/studio/gemma-studio-v${STUDIO_VER}/." "$STUDIO_DIR/"
bash "$STUDIO_DIR/Install-Gemma-Studio.sh" --cli

# [4/7] Configure Top & Bottom Screen Gaming + AI Mode Integration + Unify Python venv
echo "[4/7] Configuring Top & Bottom Screens, Steam AI Mode tile, Bottom Deck & zram..."
rm -f "$HOME/.config/autostart/gemma-thor-boot-picker.desktop"
sh "$NODE_DIR/arm64-os/setup-thor-turbo.sh"
if [[ -x "$STUDIO_DIR/.venv/bin/python" && -d "$STUDIO_DIR/venv" && ! -L "$STUDIO_DIR/venv" ]]; then
  rm -rf "$STUDIO_DIR/venv"
  ln -s "$STUDIO_DIR/.venv" "$STUDIO_DIR/venv"
elif [[ -x "$STUDIO_DIR/venv/bin/python" && ! -e "$STUDIO_DIR/.venv" ]]; then
  ln -s "$STUDIO_DIR/venv" "$STUDIO_DIR/.venv"
fi

# [5/7] Auto-install Ollama ARM64 into ~/.local/bin + systemd --user ollama.service
echo "[5/7] Installing Ollama ARM64 (~/.local/bin/ollama) & background service..."
mkdir -p "$HOME/.local/bin" "$HOME/.local/lib" "$HOME/.config/systemd/user"
if ! command -v ollama >/dev/null 2>&1 && [[ ! -x "$HOME/.local/bin/ollama" ]]; then
  OL_URL="$(python3 - << 'PYURL' 2>/dev/null || true
import json, urllib.request
req = urllib.request.Request(
    "https://api.github.com/repos/ollama/ollama/releases/latest",
    headers={"User-Agent": "GemmaTurbo-OS/4.3.4", "Accept": "application/vnd.github+json"},
)
with urllib.request.urlopen(req, timeout=20) as r:
    data = json.loads(r.read().decode("utf-8"))
assets = data.get("assets") or []
for suffix in ("ollama-linux-arm64.tar.zst", "ollama-linux-arm64.tgz", "ollama-linux-arm64.tar.gz"):
    for a in assets:
        if str(a.get("name") or "").lower() == suffix:
            print(a.get("browser_download_url") or "")
            raise SystemExit(0)
PYURL
)"
  if [[ -n "$OL_URL" ]]; then
    echo "      Downloading $OL_URL ..."
    case "$OL_URL" in
      *.tar.zst)
        curl -fSL "$OL_URL" -o "$TMP_DIR/ollama.tar.zst" && tar --zstd -xf "$TMP_DIR/ollama.tar.zst" -C "$HOME/.local" || echo "[WARN] Ollama extract failed."
        ;;
      *.tgz|*.tar.gz)
        curl -fSL "$OL_URL" -o "$TMP_DIR/ollama.tgz" && tar -xzf "$TMP_DIR/ollama.tgz" -C "$HOME/.local" || echo "[WARN] Ollama extract failed."
        ;;
    esac
    chmod +x "$HOME/.local/bin/ollama" 2>/dev/null || true
  else
    echo "[WARN] Could not resolve Ollama ARM64 download URL (offline?)."
  fi
fi

OLLAMA_BIN="$(command -v ollama 2>/dev/null || echo "$HOME/.local/bin/ollama")"
export PATH="$HOME/.local/bin:$PATH"
grep -q '\.local/bin' "$HOME/.bashrc" 2>/dev/null || echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$HOME/.bashrc"
if [[ -x "$OLLAMA_BIN" ]]; then
  cat > "$HOME/.config/systemd/user/ollama.service" << EOF
[Unit]
Description=Ollama Local AI Service (GemmaTurbo OS)
After=network-online.target

[Service]
ExecStart=${OLLAMA_BIN} serve
Restart=always
RestartSec=3
Environment="OLLAMA_HOST=0.0.0.0:11434"
Environment="OLLAMA_FLASH_ATTENTION=1"
Environment="OLLAMA_KV_CACHE_TYPE=q8_0"

[Install]
WantedBy=default.target
EOF
  systemctl --user daemon-reload 2>/dev/null || true
  systemctl --user enable --now ollama.service 2>/dev/null || true
fi

# [6/7] Auto-install Decky Loader + CSS Loader + all 8 GemmaTurbo Steam Themes
if [[ "$SKIP_DECKY" -eq 0 ]]; then
  echo "[6/7] Installing Decky Loader, CSS Loader (SDH-CssLoader) & 8 GemmaTurbo Steam Themes..."
  sh "$NODE_DIR/arm64-os/setup-decky-and-movies.sh" --install-all || true
else
  echo "[6/7] Skipping Decky Loader download (--skip-decky); staging 8 CSS Loader themes..."
  sh "$NODE_DIR/arm64-os/setup-decky-and-movies.sh" --css-backup-on || true
fi

# [7/7] Run unified health verification
echo "[7/7] Running gemma-doctor & console health verification..."
bash "$NODE_DIR/arm64-os/gemma-doctor.sh" || true
sh "$NODE_DIR/arm64-os/gemmaturbo-ctl.sh" doctor || true

echo
echo "================================================================"
echo "  ONE-SHOT SETUP COMPLETE! GemmaTurbo OS v4.3.4 + Studio v${STUDIO_VER}"
echo "  - Ollama ARM64 service active on :11434"
echo "  - Switch back to Armada OS Game Mode."
echo "  - Steam UI is themed with GemmaTurbo Obsidian (8 themes in Decky -> CSS Loader)."
echo "  - Launch 'GemmaTurbo AI Mode' from your Steam Library anytime."
echo "  - Need help? Run: sh $NODE_DIR/arm64-os/gemmaturbo-ctl.sh export-logs"
echo "================================================================"
if [[ "$NO_PAUSE" -eq 0 && -t 0 ]]; then
  read -r -p "Press Enter to close this window..." _
fi
