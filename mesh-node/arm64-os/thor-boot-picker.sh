#!/bin/sh
# GemmaTurbo OS v4.3.4 / Gemma Suite v12.3.4 — Boot-Time Game | AI Picker (POSIX)
# Runs automatically at login (or manually anytime).
#   Game -> Trims ALL AI daemons (auto-selects Ultra Turbo when AC/docked) & launches Steam
#   AI   -> Starts Ollama + Mesh Node (:8421) + FULL local Gemma Studio (:8420) & opens kiosk
# Zero leftover picker memory: exits immediately after your choice.
set -eu

NODE_DIR="${GEMMA_NODE_DIR:-$HOME/.local/share/gemma-node}"
STUDIO_DIR="${GEMMA_STUDIO_DIR:-$HOME/.local/share/gemma-studio}"
SWITCHER="$NODE_DIR/gemma-node-mode-switch.sh"
PICKER_HTML="$NODE_DIR/arm64-os/thor_boot_picker.html"
STUDIO_URL="${GEMMA_STUDIO_URL:-http://127.0.0.1:8420}"

is_on_ac() {
  for p in /sys/class/power_supply/AC*/online /sys/class/power_supply/*usb*/online /sys/class/power_supply/Mains*/online; do
    if [ -r "$p" ] && [ "$(cat "$p" 2>/dev/null || echo 0)" = "1" ]; then
      return 0
    fi
  done
  return 1
}


start_bottom_deck() {
  DECK_PY="$NODE_DIR/arm64-os/thor-bottom-deck.py"
  if [ -f "$DECK_PY" ] && ! pgrep -f "thor-bottom-deck.py" >/dev/null 2>&1; then
    nohup python3 "$DECK_PY" >/tmp/thor-bottom-deck.log 2>&1 </dev/null &
    sleep 0.5
  fi
  BROWSER="$(find_browser || true)"
  if [ -n "$BROWSER" ] && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
    case "$BROWSER" in
      firefox) nohup "$BROWSER" --kiosk "http://127.0.0.1:8428" >/dev/null 2>&1 </dev/null & ;;
      *)       nohup "$BROWSER" --kiosk --no-first-run --disable-infobars --window-position=0,1080 --app="http://127.0.0.1:8428" >/dev/null 2>&1 </dev/null & ;;
    esac
  fi
}

launch_game() {
  start_bottom_deck || true
  if is_on_ac; then
    echo "[BootPicker] Docked/AC detected -> Game Mode (ULTRA TURBO)"
    "$SWITCHER" turbo || true
  else
    echo "[BootPicker] Battery detected -> Game Mode (Balanced)"
    "$SWITCHER" game || true
  fi

  [ -f "$HOME/.config/gemma-thor/thor-game-env.sh" ] && . "$HOME/.config/gemma-thor/thor-game-env.sh"

  if [ -n "${XDG_CURRENT_DESKTOP:-}" ]; then
    echo "[BootPicker] Desktop session ($XDG_CURRENT_DESKTOP) active -> Game Mode tuning applied (skipping nested gamescope-session)."
    exit 0
  elif command -v gamescope-session >/dev/null 2>&1; then
    exec gamescope-session
  elif command -v steam >/dev/null 2>&1; then
    exec steam -bigpicture
  else
    echo "[WARN] Steam not found in PATH. Game Mode tuning is active and ready."
    exit 0
  fi
}

find_browser() {
  for b in chromium chromium-browser google-chrome brave-browser firefox; do
    if command -v "$b" >/dev/null 2>&1; then
      echo "$b"
      return 0
    fi
  done
  return 1
}

launch_ai_kiosk() {
  start_bottom_deck || true
  echo "[BootPicker] Starting AI Turbo Mode + Full Local Gemma Studio + Mesh Worker..."
  "$SWITCHER" ai || true

  if [ -x "$NODE_DIR/arm64-os/launch-gemma-studio-ai.sh" ]; then exec "$NODE_DIR/arm64-os/launch-gemma-studio-ai.sh"; fi
  # Fallback:
  if ! curl -fsS -m 1 "$STUDIO_URL/api/health" >/dev/null 2>&1; then
    if [ -f "$STUDIO_DIR/app/backend/server.py" ]; then
      (cd "$STUDIO_DIR" && nohup python3 -m app.backend.server >/tmp/gemma-studio-thor.log 2>&1 </dev/null &)
    elif [ -f "$STUDIO_DIR/app/gemma_studio_app.py" ]; then
      (cd "$STUDIO_DIR" && nohup python3 "$STUDIO_DIR/app/gemma_studio_app.py" >/tmp/gemma-studio-thor.log 2>&1 </dev/null &)
    elif [ -f "$STUDIO_DIR/launch.sh" ]; then
      (cd "$STUDIO_DIR" && nohup sh "$STUDIO_DIR/launch.sh" >/tmp/gemma-studio-thor.log 2>&1 </dev/null &)
    fi
    i=0
    while [ "$i" -lt 20 ]; do
      curl -fsS -m 1 "$STUDIO_URL/api/health" >/dev/null 2>&1 && break
      sleep 0.5
      i=$((i + 1))
    done
  fi

  BROWSER="$(find_browser || true)"
  if [ -n "$BROWSER" ]; then
    case "$BROWSER" in
      firefox) exec "$BROWSER" --kiosk "$STUDIO_URL" ;;
      *)       exec "$BROWSER" --kiosk --no-first-run --disable-infobars --app="$STUDIO_URL" ;;
    esac
  else
    echo "[OK] Local Gemma Studio + Mesh Worker active. Open $STUDIO_URL"
    exit 0
  fi
}

# Allow direct invocation: thor-boot-picker.sh game | ai
if [ "${1:-}" = "game" ]; then launch_game; fi
if [ "${1:-}" = "ai" ]; then launch_ai_kiosk; fi

# GUI one-shot picker (exits immediately after click/Enter, zero leftover RAM)
CHOICE=""
if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && [ -f "$PICKER_HTML" ] && command -v python3 >/dev/null 2>&1; then
  BROWSER="$(find_browser || true)"
  if [ -n "$BROWSER" ]; then
    CHOICE="$(python3 - "$PICKER_HTML" "$BROWSER" << 'PYEOF'
import http.server, json, subprocess, sys, threading, urllib.parse
from pathlib import Path

html_bytes = Path(sys.argv[1]).read_bytes()
browser = sys.argv[2]
picked = {"mode": None}
done = threading.Event()

css_path = Path(sys.argv[1]).resolve().parent / "thor_themes.css"
css_bytes = css_path.read_bytes() if css_path.is_file() else b""
cfg_file = Path.home() / ".config" / "gemma-thor" / "config.json"
active_theme = "obsidian"
default_mode = "game"
auto_secs = 3
try:
    if cfg_file.is_file():
        cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
        active_theme = str(cfg.get("theme", "obsidian") or "obsidian")
        default_mode = "ai" if cfg.get("default_boot_mode") == "ai" else "game"
        auto_secs = max(0, min(30, int(cfg.get("auto_boot_seconds", 3))))
except Exception:
    pass
html_text = html_bytes.decode("utf-8", errors="replace")
html_text = html_text.replace('<html lang="en">', f'<html lang="en" data-theme="{active_theme}">', 1)
html_text = html_text.replace('__DEFAULT_MODE__', default_mode).replace('__AUTO_SECS__', str(auto_secs))
html_bytes = html_text.encode("utf-8")

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def do_GET(self):
        req_path = urllib.parse.urlparse(self.path).path
        if req_path == "/thor_themes.css":
            self.send_response(200)
            self.send_header("Content-Type", "text/css; charset=utf-8")
            self.send_header("Content-Length", str(len(css_bytes)))
            self.end_headers()
            self.wfile.write(css_bytes)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html_bytes)))
        self.end_headers()
        self.wfile.write(html_bytes)
    def do_POST(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        m = (q.get("mode") or [""])[0]
        if m in ("game", "ai"):
            picked["mode"] = m
            self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
            done.set()
        else:
            self.send_response(400); self.end_headers()

srv = http.server.HTTPServer(("127.0.0.1", 0), Handler)
port = srv.server_address[1]
t = threading.Thread(target=srv.serve_forever, daemon=True)
t.start()
url = f"http://127.0.0.1:{port}/"
args = [browser, "--kiosk", url] if "firefox" in browser else [browser, "--kiosk", "--no-first-run", "--disable-infobars", f"--app={url}"]
proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
done.wait()
try: proc.terminate()
except Exception: pass
srv.shutdown()
print(picked["mode"] or "")
PYEOF
)"
  fi
fi

# Clean terminal fallback if no GUI browser available
if [ -z "$CHOICE" ]; then
  clear 2>/dev/null || true
  echo "======================================="
  echo "      GemmaTurbo OS  v4.3.4"
  echo "======================================="
  echo "  1) Game  (Zero AI daemons -> Steam)"
  echo "  2) AI    (Local Gemma Studio + Mesh)"
  echo ""
  printf "Select [1/2]: "
  read -r ANS
  case "${ANS:-1}" in
    2|ai|AI) CHOICE="ai" ;;
    *)       CHOICE="game" ;;
  esac
fi

case "$CHOICE" in
  ai)   launch_ai_kiosk ;;
  *)    launch_game ;;
esac
