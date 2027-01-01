#!/bin/sh
# GemmaTurbo OS v4.4.0 — Automated Decky Loader, CSS Loader Themes & Boot/Close Animation Installer
# Installs GemmaTurbo System UI v1.5.1, Clean Console Home v1.5.0, and 1080p 60fps VP9+Opus Boot & Close Movies.
set -eu

NODE_DIR="${GEMMA_NODE_DIR:-$HOME/.local/share/gemma-node}"
CFG_PY="$NODE_DIR/arm64-os/thor-config.py"
SYNC_PY="$NODE_DIR/arm64-os/thor-sync-theme.py"
BUNDLED_THEMES="$NODE_DIR/arm64-os/css-loader-themes"
BUNDLED_MOVIES="$NODE_DIR/arm64-os/movies"
HB_ROOT="$HOME/homebrew"
HB_THEMES="$HB_ROOT/themes"
HB_PLUGINS="$HB_ROOT/plugins"
HB_SERVICES="$HB_ROOT/services"

mkdir -p "$HOME/.config/gemma-thor" 2>/dev/null || true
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
  TMP_DECKY="$(mktemp -d)"
  if curl -fsSL "https://github.com/SteamDeckHomebrew/decky-loader/releases/latest/download/install_release.sh" -o "$TMP_DECKY/install_release.sh"; then
    chmod +x "$TMP_DECKY/install_release.sh"
    sh "$TMP_DECKY/install_release.sh" || echo "[WARN] Decky installer exited non-zero (continuing)."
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
  CSS_URL="https://github.com/DeckThemes/SDH-CssLoader/releases/latest/download/SDH-CssLoader.zip"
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
      $SUDO_CMD cp -a "$TMP_CSS/extract/SDH-CssLoader" "$HB_PLUGINS/SDH-CssLoader" || true
    else
      $SUDO_CMD mkdir -p "$HB_PLUGINS/SDH-CssLoader" || true
      $SUDO_CMD cp -a "$TMP_CSS/extract/." "$HB_PLUGINS/SDH-CssLoader/" || true
    fi
    $SUDO_CMD chmod -R a+rX "$HB_PLUGINS/SDH-CssLoader" 2>/dev/null || true
  fi
  rm -rf "$TMP_CSS"
}

install_gemma_css_themes() {
  echo "[Themes] Installing GemmaTurbo System UI v1.5.1 & Clean Console Home v1.5.0 into $HB_THEMES ..."
  if [ ! -w "$HB_THEMES" ] && command -v sudo >/dev/null 2>&1; then
    sudo mkdir -p "$HB_THEMES" || true
    sudo chown -R "$(id -un):$(id -gn)" "$HB_THEMES" 2>/dev/null || true
  else
    mkdir -p "$HB_THEMES" 2>/dev/null || true
  fi
  # Clean legacy superseded themes if present
  rm -rf "$HB_THEMES/GemmaTurbo-OS-Theme-Suite" 2>/dev/null || true
  if [ -d "$BUNDLED_THEMES" ]; then
    cp -a "$BUNDLED_THEMES/." "$HB_THEMES/" || (command -v sudo >/dev/null 2>&1 && sudo cp -a "$BUNDLED_THEMES/." "$HB_THEMES/") || true
  fi
  CFG_USER="$HB_THEMES/config_USER.json"
  if [ ! -f "$CFG_USER" ]; then
    cat > "$CFG_USER" << 'JSONCFG'
{
  "GemmaTurbo System UI": {
    "enabled": true,
    "Color Theme": "Obsidian",
    "Dark Mode": "Yes",
    "Toggle & Slider Style": "Theme Pulse",
    "Pulsing Focus Ring": "Yes"
  },
  "Clean Console Home": {
    "enabled": true,
    "Carousel Position": "Bottom Flush",
    "Game Titles": "Hidden (Flush Art)",
    "Backdrop Style": "Blurred Dimmed Art",
    "Hide Home Clutter": "Yes"
  }
}
JSONCFG
  fi
  [ -f "$CFG_PY" ] && python3 "$CFG_PY" set decky.css_loader_backup true >/dev/null 2>&1 || true
  [ -f "$SYNC_PY" ] && python3 "$SYNC_PY" --css-loader >/dev/null 2>&1 || true
  if command -v sudo >/dev/null 2>&1; then
    sudo systemctl restart plugin_loader 2>/dev/null || true
  fi
  echo "[OK] Installed GemmaTurbo System UI v1.5.1 + Clean Console Home v1.5.0."
}

install_gemma_movies() {
  BOOT_SRC="$BUNDLED_MOVIES/gemmaturbo_os_boot.webm"
  CLOSE_SRC="$BUNDLED_MOVIES/gemmaturbo_os_close.webm"
  if [ ! -f "$BOOT_SRC" ] || [ ! -f "$CLOSE_SRC" ]; then
    echo "[WARN] Bundled boot/close .webm animations not found in $BUNDLED_MOVIES"
    return 0
  fi
  echo "[Movies] Installing GemmaTurbo OS 1080p 60fps Boot & Close animations..."
  for MDIR in "$HOME/.local/share/Steam/config/uioverrides/movies" "$HOME/.steam/root/config/uioverrides/movies"; do
    mkdir -p "$MDIR" 2>/dev/null || true
    cp -f "$BOOT_SRC"  "$MDIR/deck_startup.webm"
    cp -f "$CLOSE_SRC" "$MDIR/deck-suspend-animation.webm"
    cp -f "$CLOSE_SRC" "$MDIR/deck-suspend-animation-from-throbber.webm"
    cp -f "$CLOSE_SRC" "$MDIR/steam_os_suspend.webm"
    cp -f "$CLOSE_SRC" "$MDIR/steam_os_suspend_from_throbber.webm"
  done
  for AC_BASE in "$HB_ROOT/data/Animation Changer/animations" "$HB_ROOT/data/SDH-AnimationChanger/animations"; do
    if [ -d "$(dirname "$AC_BASE")" ]; then
      TARGET="$AC_BASE/GemmaTurbo-OS"
      mkdir -p "$TARGET" 2>/dev/null || true
      cp -f "$BOOT_SRC"  "$TARGET/deck_startup.webm"
      cp -f "$CLOSE_SRC" "$TARGET/deck-suspend-animation.webm"
      cp -f "$CLOSE_SRC" "$TARGET/deck-suspend-animation-from-throbber.webm"
      cp -f "$CLOSE_SRC" "$TARGET/steam_os_suspend.webm"
      cp -f "$CLOSE_SRC" "$TARGET/steam_os_suspend_from_throbber.webm"
      echo "  [OK] Decky Animation Changer set installed: $TARGET"
    fi
  done
  echo "[OK] GemmaTurbo OS boot & close animations installed."
}

case "${1:-prep}" in
  --disable)
    [ -f "$CFG_PY" ] && python3 "$CFG_PY" set decky.enabled false >/dev/null 2>&1 || true
    exit 0
    ;;
  --enable)
    [ -f "$CFG_PY" ] && python3 "$CFG_PY" set decky.enabled true >/dev/null 2>&1 || true
    exit 0
    ;;
  --install-movies)
    install_gemma_movies
    ;;
  --install-decky)
    install_decky_loader
    ;;
  --install-css)
    install_css_loader_plugin
    install_gemma_css_themes
    install_gemma_movies
    ;;
  --install-all)
    install_decky_loader
    install_css_loader_plugin
    install_gemma_css_themes
    install_gemma_movies
    ;;
  *)
    [ -f "$CFG_PY" ] && python3 "$CFG_PY" migrate >/dev/null 2>&1 || true
    install_gemma_css_themes
    install_gemma_movies
    ;;
esac

echo "[OK] Decky + CSS Loader Themes + GemmaTurbo OS Boot/Close Animations ready."
