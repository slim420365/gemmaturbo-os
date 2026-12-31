#!/usr/bin/env bash
# Gemma Suite v10.3.0 — Install Linux / Bazzite System-Update Auto-Update Hooks (no sudo)
# 1. Installs ~/.local/bin/gemma-studio-auto-update
# 2. Adds "Gemma Studio" to ~/.config/topgrade.toml so Bazzite `ujust update` / `topgrade` updates it automatically
# 3. Installs & enables systemd --user timer (gemma-studio-autoupdate.timer) for all Linux distros

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOCAL_BIN="$HOME/.local/bin"
UPD_SRC="$SCRIPT_DIR/gemma-studio-auto-update.sh"
UPD_BIN="$LOCAL_BIN/gemma-studio-auto-update"

mkdir -p "$LOCAL_BIN"
if [ -f "$UPD_SRC" ]; then
  cp "$UPD_SRC" "$UPD_BIN"
  chmod 0755 "$UPD_BIN"
  echo "[OK] Installed $UPD_BIN"
else
  echo "[WARN] Missing $UPD_SRC"
fi

# 1. Bazzite / Universal Blue (topgrade.toml hook)
TOPG_CFG="$HOME/.config/topgrade.toml"
mkdir -p "$(dirname "$TOPG_CFG")"
python3 - "$TOPG_CFG" "$UPD_BIN" << 'PYEOF'
from pathlib import Path
import sys

cfg_path = Path(sys.argv[1])
upd_bin = sys.argv[2]
entry = f'"Gemma Studio" = "{upd_bin}"'

if cfg_path.is_file():
    txt = cfg_path.read_text(encoding="utf-8")
else:
    txt = ""

if "gemma-studio-auto-update" in txt:
    print(f"[OK] topgrade hook already present in {cfg_path}")
elif "[commands]" in txt:
    lines = txt.splitlines()
    out = []
    inserted = False
    for line in lines:
        out.append(line)
        if not inserted and line.strip() == "[commands]":
            out.append(entry)
            inserted = True
    cfg_path.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"[OK] Added Gemma Studio hook to existing [commands] in {cfg_path}")
else:
    sep = "\n" if txt and not txt.endswith("\n") else ""
    cfg_path.write_text(f"{txt}{sep}\n[commands]\n{entry}\n", encoding="utf-8")
    print(f"[OK] Created [commands] Gemma Studio hook in {cfg_path}")
PYEOF

# 2. Universal Linux systemd --user timer (no sudo required)
SYS_USER_DIR="$HOME/.config/systemd/user"
mkdir -p "$SYS_USER_DIR"

cat > "$SYS_USER_DIR/gemma-studio-autoupdate.service" << EOF
[Unit]
Description=Gemma Studio Auto-Updater (GitHub Releases)
After=network-online.target

[Service]
Type=oneshot
ExecStart=$UPD_BIN --quiet
EOF

cat > "$SYS_USER_DIR/gemma-studio-autoupdate.timer" << EOF
[Unit]
Description=Check for Gemma Studio updates automatically

[Timer]
OnBootSec=5min
OnUnitActiveSec=6h
Persistent=true

[Install]
WantedBy=timers.target
EOF

if command -v systemctl >/dev/null 2>&1; then
  systemctl --user daemon-reload 2>/dev/null || true
  systemctl --user enable --now gemma-studio-autoupdate.timer 2>/dev/null || true
  echo "[OK] Enabled systemd --user timer: gemma-studio-autoupdate.timer"
else
  echo "[INFO] systemctl not found; topgrade hook is ready."
fi

echo ""
echo "Done! From now on:"
echo "  - On Bazzite / Universal Blue: running 'ujust update' (topgrade) auto-updates Gemma Studio."
echo "  - On any Linux distro: systemd --user checks every 6 hours, or run 'gemma-studio-auto-update' anytime."
