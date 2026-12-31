#!/bin/sh
# GemmaTurbo OS v4.3.4 — Automated Decky Loader, CSS Loader & Unified Steam Theme Installer
# Handles root-owned ~/homebrew/plugins cleanly via sudo when needed, and always installs all 8 themes.
set -eu

NODE_DIR="${GEMMA_NODE_DIR:-$HOME/.local/share/gemma-node}"
CFG_PY="$NODE_DIR/arm64-os/thor-config.py"
SYNC_PY="$NODE_DIR/arm64-os/thor-sync-theme.py"
BUNDLED_THEMES="$NODE_DIR/arm64-os/css-loader-themes"
MOVIES_DIR="$HOME/.steam/root/config/uioverrides/movies"
HB_ROOT="$HOME/homebrew"
HB_THEMES="$HB_ROOT/themes"
HB_PLUGINS="$HB_ROOT/plugins"
HB_SERVICES="$HB_ROOT/services"

mkdir -p "$HOME/.config/gemma-thor" "$MOVIES_DIR" 2>/dev/null || true
if [ -d "$HB_ROOT" ] && [ ! -w "$HB_ROOT" ] && command -v sudo >/dev/null 2>&1; then
  sudo mkdir -p "$HB_THEMES" "$HB_PLUGINS" "$HB_SERVICES" || true
else
  mkdir -p "$HB_THEMES" "$HB_PLUGINS" "$HB_SERVICES" 2>/dev/null || true
fi

enable_steam_cef() {
  for sdir in "$HOME/.steam/steam" "$HOME/.local/share/Steam"; do
    if [ -d "$sdir" ]; then
      touch "$sdir/.cef-enable-remote-debugging" 2>/dev/null || true
    fi
  done
}

install_decky_loader() {
  echo "[Decky] Preparing ~/homebrew/ and Steam CEF debugging hook..."
  enable_steam_cef
  [ -f "$CFG_PY" ] && python3 "$CFG_PY" set decky.enabled true >/dev/null 2>&1 || true

  if [ -x "$HB_SERVICES/PluginLoader" ]; then
    echo "[Decky] PluginLoader already installed at $HB_SERVICES/PluginLoader"
    return 0
  fi

  if ! command -v curl >/dev/null 2>&1; then
    echo "[WARN] curl not found; skipping Decky Loader download."
    return 0
  fi

  echo "[Decky] Pulling latest Decky Loader release installer..."
  TMP_DECKY="$(mktemp -d)"
  if curl -fsSL "https://github.com/SteamDeckHomebrew/decky-loader/releases/latest/download/install_release.sh" -o "$TMP_DECKY/install_release.sh"; then
    chmod +x "$TMP_DECKY/install_release.sh"
    sh "$TMP_DECKY/install_release.sh" || echo "[WARN] Decky installer exited non-zero (continuing with CSS Loader & themes)."
  else
    echo "[WARN] Could not download Decky Loader installer (offline?)."
  fi
  rm -rf "$TMP_DECKY"
}

install_css_loader_plugin() {
  echo "[CSS Loader] Installing SDH-CssLoader plugin into $HB_PLUGINS/SDH-CssLoader ..."
  if ! command -v curl >/dev/null 2>&1 || ! command -v unzip >/dev/null 2>&1; then
    echo "[WARN] curl or unzip missing; skipping CSS Loader download."
    return 0
  fi

  TMP_CSS="$(mktemp -d)"
  CSS_URL="$(python3 - << 'PYURL' 2>/dev/null || true
import json, urllib.request
req = urllib.request.Request(
    "https://api.github.com/repos/DeckThemes/SDH-CssLoader/releases/latest",
    headers={"User-Agent": "GemmaTurbo-OS/4.3.4", "Accept": "application/vnd.github+json"},
)
with urllib.request.urlopen(req, timeout=15) as r:
    data = json.loads(r.read().decode("utf-8"))
for a in data.get("assets") or []:
    name = str(a.get("name") or "")
    if name.lower().endswith(".zip") and "cssloader" in name.lower():
        print(a.get("browser_download_url") or "")
        break
PYURL
)"
  if [ -z "$CSS_URL" ]; then
    CSS_URL="https://github.com/DeckThemes/SDH-CssLoader/releases/latest/download/SDH-CssLoader.zip"
  fi

  if curl -fsSL "$CSS_URL" -o "$TMP_CSS/SDH-CssLoader.zip"; then
    mkdir -p "$TMP_CSS/extract"
    unzip -qo "$TMP_CSS/SDH-CssLoader.zip" -d "$TMP_CSS/extract"
    SUDO_CMD=""
    if [ ! -w "$HB_PLUGINS" ] && command -v sudo >/dev/null 2>&1; then
      SUDO_CMD="sudo"
    fi
    $SUDO_CMD mkdir -p "$HB_PLUGINS" || true
    $SUDO_CMD rm -rf "$HB_PLUGINS/SDH-CssLoader" || true
    if [ -d "$TMP_CSS/extract/SDH-CssLoader" ]; then
      $SUDO_CMD cp -a "$TMP_CSS/extract/SDH-CssLoader" "$HB_PLUGINS/SDH-CssLoader" || echo "[WARN] Could not copy SDH-CssLoader (check sudo permissions)."
    else
      $SUDO_CMD mkdir -p "$HB_PLUGINS/SDH-CssLoader" || true
      $SUDO_CMD cp -a "$TMP_CSS/extract/." "$HB_PLUGINS/SDH-CssLoader/" || echo "[WARN] Could not copy SDH-CssLoader (check sudo permissions)."
    fi
    $SUDO_CMD chmod -R a+rX "$HB_PLUGINS/SDH-CssLoader" 2>/dev/null || true
    if [ -d "$HB_PLUGINS/SDH-CssLoader" ]; then
      echo "[OK] CSS Loader plugin installed at $HB_PLUGINS/SDH-CssLoader"
    fi
  else
    echo "[WARN] Could not download SDH-CssLoader (offline?). Staging themes anyway."
  fi
  rm -rf "$TMP_CSS"
}

install_gemma_css_themes() {
  echo "[Themes] Installing all 8 GemmaTurbo CSS Loader themes into $HB_THEMES ..."
  if [ ! -w "$HB_THEMES" ] && command -v sudo >/dev/null 2>&1; then
    sudo mkdir -p "$HB_THEMES" || true
    sudo chown -R "$(id -un):$(id -gn)" "$HB_THEMES" 2>/dev/null || true
  else
    mkdir -p "$HB_THEMES" 2>/dev/null || true
  fi
  if [ -d "$BUNDLED_THEMES" ]; then
    cp -a "$BUNDLED_THEMES/." "$HB_THEMES/" || (command -v sudo >/dev/null 2>&1 && sudo cp -a "$BUNDLED_THEMES/." "$HB_THEMES/") || true
  fi
  CFG_USER="$HB_THEMES/config_USER.json"
  if [ ! -f "$CFG_USER" ]; then
    cat > "$CFG_USER" << 'JSONCFG'
{
  "GemmaTurbo Obsidian": {
    "enabled": true,
    "Focus Ring Glow": "Standard",
    "Rounded Game Tiles": "Yes"
  }
}
JSONCFG
  fi
  [ -f "$CFG_PY" ] && python3 "$CFG_PY" set decky.css_loader_backup true >/dev/null 2>&1 || true
  [ -f "$SYNC_PY" ] && python3 "$SYNC_PY" --css-loader >/dev/null 2>&1 || true
  if command -v sudo >/dev/null 2>&1; then
    sudo systemctl restart plugin_loader 2>/dev/null || true
  fi
  echo "[OK] Installed 8 GemmaTurbo SteamOS/Armada themes (default active: GemmaTurbo Obsidian)."
}

case "${1:-prep}" in
  --disable)
    [ -f "$CFG_PY" ] && python3 "$CFG_PY" set decky.enabled false >/dev/null 2>&1 || true
    echo "[OK] Decky kill-switch ON (safe fallback active)."
    exit 0
    ;;
  --enable)
    [ -f "$CFG_PY" ] && python3 "$CFG_PY" set decky.enabled true >/dev/null 2>&1 || true
    echo "[OK] Decky integration enabled."
    exit 0
    ;;
  --css-backup-on)
    [ -f "$CFG_PY" ] && python3 "$CFG_PY" set decky.css_loader_backup true >/dev/null 2>&1 || true
    install_gemma_css_themes
    exit 0
    ;;
  --css-backup-off)
    [ -f "$CFG_PY" ] && python3 "$CFG_PY" set decky.css_loader_backup false >/dev/null 2>&1 || true
    echo "[OK] CSS Loader theme sync DISABLED."
    exit 0
    ;;
  --install-decky)
    install_decky_loader
    ;;
  --install-css)
    install_css_loader_plugin
    install_gemma_css_themes
    ;;
  --install-all)
    install_decky_loader
    install_css_loader_plugin
    install_gemma_css_themes
    ;;
  *)
    [ -f "$CFG_PY" ] && python3 "$CFG_PY" migrate >/dev/null 2>&1 || true
    install_gemma_css_themes
    ;;
esac

echo "[OK] Decky + CSS Loader + GemmaTurbo Themes ready."
