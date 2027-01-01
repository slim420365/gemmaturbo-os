#!/bin/sh
# GemmaTurbo OS v4.3.4 / Gemma Suite v12.3.4 — Unified Console Mode Orchestrator
# Modes:
#   gemmaturbo-ctl.sh picker       -> Steam Library tile target (2-card console picker: Workstation | Accelerator)
#   gemmaturbo-ctl.sh workstation  -> Bare-metal Full-Fat Gemma Studio v12.3.4 + Bottom-Screen Companion (:8428)
#   gemmaturbo-ctl.sh accelerator  -> Headless Clamshell Accelerator (lid-closed RAM/CPU pool, screens off)
#   gemmaturbo-ctl.sh game         -> Zero-daemon Game Mode (flushes AI RAM, restores SteamOS Gamescope)
#   gemmaturbo-ctl.sh status       -> Live mode, RAM, temp & service summary
#   gemmaturbo-ctl.sh doctor       -> Pre-flight GemmaTurbo OS / Linux health check
#   gemmaturbo-ctl.sh reset-defaults -> Clean safety hatch restoring clean GemmaTurbo OS defaults

ACTION="${1:-status}"
NODE_DIR="${GEMMA_NODE_DIR:-$HOME/.local/share/gemma-node}"
STUDIO_DIR="${GEMMA_STUDIO_DIR:-$HOME/.local/share/gemma-studio}"
STATE_FILE="/tmp/gemmaturbo-mode.state"
STUDIO_URL="${GEMMA_STUDIO_URL:-http://127.0.0.1:8420}"
DECK_URL="http://127.0.0.1:8428"

find_browser_cmd() {
  if command -v chromium >/dev/null 2>&1; then
    echo "chromium"
  elif command -v chromium-browser >/dev/null 2>&1; then
    echo "chromium-browser"
  elif command -v google-chrome >/dev/null 2>&1; then
    echo "google-chrome"
  elif command -v firefox >/dev/null 2>&1; then
    echo "firefox"
  elif command -v flatpak >/dev/null 2>&1 && flatpak info org.chromium.Chromium >/dev/null 2>&1; then
    echo "flatpak-chromium"
  elif command -v flatpak >/dev/null 2>&1 && flatpak info com.google.Chrome >/dev/null 2>&1; then
    echo "flatpak-chrome"
  elif command -v flatpak >/dev/null 2>&1 && flatpak info org.mozilla.firefox >/dev/null 2>&1; then
    echo "flatpak-firefox"
  else
    echo ""
  fi
}

open_kiosk_fg() {
  URL="$1"
  BR="$(find_browser_cmd)"
  USE_CAGE=0
  if [ "${GEMMATURBO_USE_CAGE:-1}" = "1" ] && [ -z "${XDG_CURRENT_DESKTOP:-}" ] && command -v cage >/dev/null 2>&1; then
    USE_CAGE=1
  fi
  case "$BR" in
    chromium|chromium-browser|google-chrome)
      if [ "$USE_CAGE" = "1" ]; then
        cage -s -- "$BR" --kiosk --no-first-run --disable-infobars --app="$URL"
      else
        "$BR" --kiosk --no-first-run --disable-infobars --app="$URL"
      fi
      ;;
    firefox)
      firefox --kiosk "$URL"
      ;;
    flatpak-chromium)
      flatpak run org.chromium.Chromium --kiosk --no-first-run --disable-infobars --app="$URL"
      ;;
    flatpak-chrome)
      flatpak run com.google.Chrome --kiosk --no-first-run --disable-infobars --app="$URL"
      ;;
    flatpak-firefox)
      flatpak run org.mozilla.firefox --kiosk "$URL"
      ;;
    *)
      echo "[INFO] No local browser found. Open $URL from another device on LAN."
      return 1
      ;;
  esac
}

open_kiosk_bg() {
  URL="$1"
  POS="$2"
  BR="$(find_browser_cmd)"
  case "$BR" in
    chromium|chromium-browser|google-chrome)
      nohup "$BR" --kiosk --no-first-run --disable-infobars --window-position="$POS" --app="$URL" >/dev/null 2>&1 </dev/null &
      ;;
    firefox)
      nohup firefox --kiosk "$URL" >/dev/null 2>&1 </dev/null &
      ;;
    flatpak-chromium)
      nohup flatpak run org.chromium.Chromium --kiosk --no-first-run --disable-infobars --window-position="$POS" --app="$URL" >/dev/null 2>&1 </dev/null &
      ;;
    flatpak-chrome)
      nohup flatpak run com.google.Chrome --kiosk --no-first-run --disable-infobars --window-position="$POS" --app="$URL" >/dev/null 2>&1 </dev/null &
      ;;
    flatpak-firefox)
      nohup flatpak run org.mozilla.firefox --kiosk "$URL" >/dev/null 2>&1 </dev/null &
      ;;
  esac
}

stop_all_ai() {
  # Unload any warm Ollama models first to immediately free RAM
  if command -v ollama >/dev/null 2>&1 && pgrep -x ollama >/dev/null 2>&1; then
    for m in $(ollama ps 2>/dev/null | awk 'NR>1 {print $1}'); do
      ollama stop "$m" >/dev/null 2>&1 || true
    done
  fi
  pkill -f "uvicorn backend.main:app" 2>/dev/null || true
  pkill -f "thor-clamshell-watchdog.py" 2>/dev/null || true
  pkill -f "gemma_node_agent.py" 2>/dev/null || true
  pkill -f "thor-bottom-deck.py" 2>/dev/null || true
  pkill -x ollama 2>/dev/null || true
  rm -f /tmp/gemmaturbo-accelerator.json
}

start_ollama_baremetal() {
  if command -v ollama >/dev/null 2>&1 && ! pgrep -x ollama >/dev/null 2>&1; then
    OLLAMA_HOST=0.0.0.0:11434 \
    OLLAMA_FLASH_ATTENTION=1 \
    OLLAMA_KV_CACHE_TYPE=q8_0 \
    OLLAMA_NUM_PARALLEL=2 \
    OLLAMA_KEEP_ALIVE=10m \
    nohup ollama serve >/tmp/ollama-thor.log 2>&1 </dev/null &
    sleep 1
  fi
}

start_bottom_deck_daemon() {
  DECK_PY="$NODE_DIR/arm64-os/thor-bottom-deck.py"
  if [ -f "$DECK_PY" ] && ! pgrep -f "thor-bottom-deck.py" >/dev/null 2>&1; then
    nohup python3 "$DECK_PY" >/tmp/thor-bottom-deck.log 2>&1 </dev/null &
    sleep 0.4
  fi
}

enter_game_mode() {
  echo "game" > "$STATE_FILE"
  stop_all_ai
  if [ -x "$NODE_DIR/gemma-node-mode-switch.sh" ]; then
    "$NODE_DIR/gemma-node-mode-switch.sh" game >/dev/null 2>&1 || true
  fi
  # Restore display brightness if coming out of Clamshell Accelerator
  for bl in /sys/class/backlight/*/brightness; do
    if [ -w "$bl" ]; then
      MAXB=$(cat "$(dirname "$bl")/max_brightness" 2>/dev/null || echo 100)
      echo $((MAXB * 70 / 100)) > "$bl" 2>/dev/null || true
    fi
  done
  command -v xset >/dev/null 2>&1 && xset dpms force on 2>/dev/null || true
  echo "[GemmaTurbo v4.3.4] Zero-Daemon Game Mode active (100% RAM reclaimed)."
  # Never exec gamescope-session if already inside Desktop Mode
  if [ -z "${XDG_CURRENT_DESKTOP:-}" ] && command -v steam >/dev/null 2>&1; then
    if ! pgrep -x steam >/dev/null 2>&1; then
      nohup steam -bigpicture >/dev/null 2>&1 </dev/null &
    fi
  fi
}

enter_workstation_mode() {
  echo "workstation" > "$STATE_FILE"
  pkill -f "thor-clamshell-watchdog.py" 2>/dev/null || true
  rm -f /tmp/gemmaturbo-accelerator.json
  start_ollama_baremetal
  start_bottom_deck_daemon

  # Start full-fat Gemma Studio v12.3.4 on 0.0.0.0:8420
  if ! curl -fsS -m 1 "$STUDIO_URL/api/health" >/dev/null 2>&1; then
    if [ -x "$STUDIO_DIR/.venv/bin/python" ] && [ -f "$STUDIO_DIR/app/backend/main.py" ]; then
      (cd "$STUDIO_DIR/app" && GEMMATURBO_OS=1 GEMMATURBO_MODE=workstation PYTHONPATH="$STUDIO_DIR/app" \
        nohup "$STUDIO_DIR/.venv/bin/python" -m uvicorn backend.main:app --host 0.0.0.0 --port 8420 >/tmp/gemma-studio-thor.log 2>&1 </dev/null &)
    elif [ -f "$STUDIO_DIR/app/backend/main.py" ]; then
      (cd "$STUDIO_DIR/app" && GEMMATURBO_OS=1 GEMMATURBO_MODE=workstation PYTHONPATH="$STUDIO_DIR/app" \
        nohup python3 -m uvicorn backend.main:app --host 0.0.0.0 --port 8420 >/tmp/gemma-studio-thor.log 2>&1 </dev/null &)
    fi
    i=0
    while [ "$i" -lt 50 ]; do
      curl -fsS -m 1 "$STUDIO_URL/api/health" >/dev/null 2>&1 && break
      sleep 0.5
      i=$((i + 1))
    done
    # Item #2: A/B Self-Healing Auto-Rollback if new Studio slot fails /api/health
    if ! curl -fsS -m 1 "$STUDIO_URL/api/health" >/dev/null 2>&1 && [ -d "${STUDIO_DIR}.prev/app" ]; then
      echo "[GemmaTurbo v4.3.4] Studio health check failed — auto-rolling back to .prev slot..."
      sh "$NODE_DIR/arm64-os/gemmaturbo-ab-update.sh" rollback || true
      (cd "$STUDIO_DIR/app" && GEMMATURBO_OS=1 GEMMATURBO_MODE=workstation PYTHONPATH="$STUDIO_DIR/app" \
        nohup "$STUDIO_DIR/.venv/bin/python" -m uvicorn backend.main:app --host 0.0.0.0 --port 8420 >/tmp/gemma-studio-thor.log 2>&1 </dev/null &)
      sleep 3
    fi
  fi

  # Open Bottom-Screen Companion on secondary display if dual-screen X11/Wayland active
  if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
    open_kiosk_bg "$DECK_URL" "0,1080"
  fi

  # Launch full-fat Gemma Studio in FOREGROUND (Steam Gamescope tracks cleanly)
  open_kiosk_fg "$STUDIO_URL"
  # When user closes Studio or clicks Game Mode, deterministically reclaim 100% RAM
  CUR_MODE=$(cat "$STATE_FILE" 2>/dev/null || echo "game")
  if [ "$CUR_MODE" = "workstation" ]; then
    enter_game_mode
  fi
}

enter_accelerator_mode() {
  echo "accelerator" > "$STATE_FILE"
  # Tear down Studio UI & browsers to maximize RAM for the Compute Mesh pool
  pkill -f "uvicorn backend.main:app" 2>/dev/null || true
  pkill -f "chromium" 2>/dev/null || true
  start_ollama_baremetal
  start_bottom_deck_daemon

  # Start lightweight Compute Mesh Worker (:8790)
  if [ -f "$NODE_DIR/gemma_node_agent.py" ] && ! pgrep -f "gemma_node_agent.py" >/dev/null 2>&1; then
    GEMMATURBO_ROLE=accelerator GEMMA_NODE_PORT=8790 \
      nohup python3 "$NODE_DIR/gemma_node_agent.py" >/tmp/gemma-accelerator-node.log 2>&1 </dev/null &
  fi

  # Blank displays so clamshell runs cool & silent
  command -v xset >/dev/null 2>&1 && xset dpms force off 2>/dev/null || true
  for bl in /sys/class/backlight/*/brightness; do
    [ -w "$bl" ] && echo 0 > "$bl" 2>/dev/null || true
  done

  # Launch Clamshell Thermal + Battery Watchdog under systemd-inhibit so lid-close NEVER suspends
  WATCHDOG="$NODE_DIR/arm64-os/thor-clamshell-watchdog.py"
  echo "[GemmaTurbo v4.3.4] Headless Clamshell Accelerator Mode ACTIVE."
  echo "  -> Lid-close suspend inhibited | RAM & CPU lent to Compute Mesh (:11434 / :8790)"
  echo "  -> Wake-on-Lid status card: $DECK_URL/accelerator"
  if command -v systemd-inhibit >/dev/null 2>&1 && [ -f "$WATCHDOG" ]; then
    systemd-inhibit --what=handle-lid-switch:sleep:idle \
      --who="GemmaTurbo Accelerator" \
      --why="Lending handheld RAM and CPU to Gemma Compute Mesh while lid is closed" \
      python3 "$WATCHDOG"
  elif [ -f "$WATCHDOG" ]; then
    python3 "$WATCHDOG"
  else
    sleep 86400
  fi
}

run_picker() {
  PICKER_HTML="$NODE_DIR/arm64-os/thor_boot_picker.html"
  BR="$(find_browser_cmd)"
  if [ -z "$BR" ] || [ ! -f "$PICKER_HTML" ]; then
    enter_workstation_mode
    return
  fi
  CHOICE=$(python3 - "$PICKER_HTML" "$BR" << 'PYPICK'
import http.server, subprocess, sys, threading, urllib.parse
from pathlib import Path

html_path = Path(sys.argv[1])
br = sys.argv[2]
css_path = html_path.parent / "thor_themes.css"
html_bytes = html_path.read_bytes()
css_bytes = css_path.read_bytes() if css_path.is_file() else b""
picked = {"mode": "game"}
done = threading.Event()

class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        p = urllib.parse.urlparse(self.path).path
        if p == "/thor_themes.css":
            self.send_response(200); self.send_header("Content-Type", "text/css"); self.end_headers(); self.wfile.write(css_bytes); return
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(html_bytes)
    def do_POST(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        m = (q.get("mode") or [""])[0]
        if m in ("workstation", "accelerator", "game"):
            picked["mode"] = m
            self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
            done.set()
        else:
            self.send_response(400); self.end_headers()

srv = http.server.HTTPServer(("127.0.0.1", 0), H)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{port}/"
if br == "firefox":
    cmd = ["firefox", "--kiosk", url]
elif br == "flatpak-firefox":
    cmd = ["flatpak", "run", "org.mozilla.firefox", "--kiosk", url]
elif br == "flatpak-chromium":
    cmd = ["flatpak", "run", "org.chromium.Chromium", "--kiosk", "--no-first-run", "--disable-infobars", f"--app={url}"]
elif br == "flatpak-chrome":
    cmd = ["flatpak", "run", "com.google.Chrome", "--kiosk", "--no-first-run", "--disable-infobars", f"--app={url}"]
else:
    cmd = [br, "--kiosk", "--no-first-run", "--disable-infobars", f"--app={url}"]

proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
while not done.is_set():
    if proc.poll() is not None:
        break
    done.wait(0.2)
try: proc.terminate()
except Exception: pass
srv.shutdown()
print(picked["mode"])
PYPICK
)
  case "$CHOICE" in
    workstation) enter_workstation_mode ;;
    accelerator) enter_accelerator_mode ;;
    *)           enter_game_mode ;;
  esac
}

run_doctor() {
  echo "=== GemmaTurbo OS v4.3.4 Doctor ==="
  [ -w "$HOME" ] && echo "  [OK] Home writable ($HOME)" || echo "  [FAIL] Home not writable"
  [ ! -f "$HOME/.config/autostart/gemma-thor-boot-picker.desktop" ] && echo "  [OK] Desktop Mode clean (no crashing autostart)" || echo "  [WARN] Legacy autostart found (run setup or reset-defaults)"
  [ -f "$STUDIO_DIR/app/backend/main.py" ] && echo "  [OK] Full-Fat Gemma Studio v12.3.4 installed ($STUDIO_DIR)" || echo "  [FAIL] Gemma Studio missing in $STUDIO_DIR"
  [ -x "$STUDIO_DIR/.venv/bin/python" ] && echo "  [OK] Isolated Python venv ready" || echo "  [WARN] Python venv missing"
  command -v ollama >/dev/null 2>&1 && echo "  [OK] Ollama ARM64 installed" || echo "  [INFO] Ollama not installed yet (mesh-only until installed)"
  BR="$(find_browser_cmd)"
  [ -n "$BR" ] && echo "  [OK] Browser detected ($BR)" || echo "  [WARN] No browser detected (install Chromium or Firefox Flatpak)"
  command -v systemd-inhibit >/dev/null 2>&1 && echo "  [OK] systemd-inhibit available (Clamshell Accelerator ready)" || echo "  [WARN] systemd-inhibit unavailable"
  [ -d "$HOME/homebrew/plugins/SDH-CssLoader" ] && echo "  [OK] Decky CSS Loader installed ($HOME/homebrew/plugins/SDH-CssLoader)" || echo "  [INFO] CSS Loader not installed yet (run setup-decky-and-movies.sh --install-all)"
  [ -d "$HOME/homebrew/themes/GemmaTurbo-Obsidian" ] && echo "  [OK] 8 GemmaTurbo CSS Loader themes staged ($HOME/homebrew/themes)" || echo "  [WARN] GemmaTurbo CSS themes missing"
  echo "  [INFO] Active Mode: $(cat "$STATE_FILE" 2>/dev/null || echo game)"
}

run_reset_defaults() {
  stop_all_ai
  rm -f "$HOME/.config/autostart/gemma-thor-boot-picker.desktop" \
        "$HOME/.config/autostart/gemma-thor-gamepad-hotkey.desktop" \
        "$HOME/.local/share/applications/gemma-studio.desktop" \
        "$HOME/.local/share/applications/gemma-bottom-deck.desktop" \
        "$HOME/.local/share/applications/gemmaturbo-doctor.desktop" \
        "$HOME/Desktop/Gemma-Studio.desktop" \
        "$STATE_FILE"
  echo "[OK] GemmaTurbo OS defaults restored cleanly (your models & data in ~/.local/share were kept safe)."
}


run_report_bug() {
  shift || true
  DESC="$*"
  if [ -z "$DESC" ]; then
    echo "Usage: gemmaturbo-ctl.sh report \"Describe what failed or crashed\""
    return 1
  fi
  PY_BIN="$(command -v python3 || echo python3)"
  "$PY_BIN" "$NODE_DIR/gemma_core/debug_logger.py" report "$DESC" --component "gemmaturbo-os"
}

run_export_logs() {
  OUT_PATH="${2:-}"
  PY_BIN="$(command -v python3 || echo python3)"
  if [ -n "$OUT_PATH" ]; then
    EXPORTED="$("$PY_BIN" "$NODE_DIR/gemma_core/debug_logger.py" export --component "gemmaturbo-os" --out "$OUT_PATH")"
  else
    EXPORTED="$("$PY_BIN" "$NODE_DIR/gemma_core/debug_logger.py" export --component "gemmaturbo-os")"
  fi
  {
    echo ""
    echo "--- GEMMATURBO DOCTOR SNAPSHOT ---"
    run_doctor 2>&1 || true
    echo ""
    echo "--- SYSTEMD / USER JOURNAL TAIL ---"
    journalctl --user -n 40 --no-pager 2>/dev/null || echo "(journalctl --user unavailable)"
  } >> "$EXPORTED"
  echo "[OK] Diagnostic log exported for Gemini troubleshooting:"
  echo "     $EXPORTED"
}

case "$ACTION" in
  picker)       run_picker ;;
  workstation)  enter_workstation_mode ;;
  accelerator)  enter_accelerator_mode ;;
  game)         enter_game_mode ;;
  dock)         sh "$NODE_DIR/arm64-os/thor-usb-dock-handler.sh" dock ;;
  doctor)       run_doctor ;;
  report)       run_report_bug "$@" ;;
  export-logs)  run_export_logs "$@" ;;
  reset-defaults) run_reset_defaults ;;
  status)       echo "GemmaTurbo OS v4.3.4 | mode=$(cat "$STATE_FILE" 2>/dev/null || echo game) | studio=$(curl -fsS -m 1 "$STUDIO_URL/api/health" >/dev/null 2>&1 && echo online || echo offline)" ;;
  *)            echo "Usage: gemmaturbo-ctl.sh {picker|workstation|accelerator|game|status|doctor|report|export-logs|reset-defaults}" ;;
esac
