#!/bin/sh
# GemmaTurbo OS v4.3.4 — Optional Dual-Screen Bottom Companion Deck Launcher (Desktop Mode safe)
NODE_DIR="${GEMMA_NODE_DIR:-$HOME/.local/share/gemma-node}"
DECK_PY="$NODE_DIR/arm64-os/thor-bottom-deck.py"
DECK_URL="http://127.0.0.1:8428"

if [ -f "$DECK_PY" ] && ! pgrep -f "thor-bottom-deck.py" >/dev/null 2>&1; then
  nohup python3 "$DECK_PY" >/tmp/thor-bottom-deck.log 2>&1 </dev/null &
  sleep 0.6
fi

if command -v chromium >/dev/null 2>&1; then
  exec chromium --kiosk --no-first-run --disable-infobars --window-position=0,1080 --app="$DECK_URL"
elif command -v firefox >/dev/null 2>&1; then
  exec firefox --kiosk "$DECK_URL"
elif command -v flatpak >/dev/null 2>&1 && flatpak info org.chromium.Chromium >/dev/null 2>&1; then
  exec flatpak run org.chromium.Chromium --kiosk --no-first-run --disable-infobars --window-position=0,1080 --app="$DECK_URL"
elif command -v flatpak >/dev/null 2>&1 && flatpak info org.mozilla.firefox >/dev/null 2>&1; then
  exec flatpak run org.mozilla.firefox --kiosk "$DECK_URL"
else
  echo "[OK] Gemma Bottom Deck is live at $DECK_URL"
fi
