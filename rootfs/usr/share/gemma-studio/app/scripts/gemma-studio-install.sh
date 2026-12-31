#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

CLI_MODE=0
TUNE_OLLAMA=0
ENABLE_TAILSCALE=0
CLEAN_VENV=0
ADD_DESKTOP_ICON=0
ADD_UPDATER_ICON=0

for arg in "$@"; do
  case "$arg" in
    --cli) CLI_MODE=1 ;;
    --tune-ollama) TUNE_OLLAMA=1 ;;
    --tailscale) ENABLE_TAILSCALE=1 ;;
    --clean-venv) CLEAN_VENV=1 ;;
    --desktop-icon) ADD_DESKTOP_ICON=1 ;;
    --updater-icon) ADD_UPDATER_ICON=1 ;;
  esac
done

if [[ "${CLI_MODE}" -eq 0 && ( -n "${DISPLAY:-}" || -n "${WAYLAND_DISPLAY:-}" ) && -f "${APP_DIR}/gemma_studio_installer.py" ]] && command -v python3 >/dev/null 2>&1; then
  set +e
  python3 "${APP_DIR}/gemma_studio_installer.py"
  GUI_RC=$?
  set -e
  if [[ "${GUI_RC}" -ne 2 ]]; then
    exit "${GUI_RC}"
  fi
fi

APP_NAME="gemma-studio"
INSTALL_DIR="${HOME}/.local/share/${APP_NAME}"
BIN_DIR="${HOME}/.local/bin"
DESKTOP_APPS_DIR="${HOME}/.local/share/applications"
USER_DESKTOP_DIR="$(xdg-user-dir DESKTOP 2>/dev/null || echo "${HOME}/Desktop")"
ICON_SVG_DIR="${HOME}/.local/share/icons/hicolor/scalable/apps"
ICON_PNG_DIR="${HOME}/.local/share/icons/hicolor/256x256/apps"
SYSTEMD_DIR="${HOME}/.config/systemd/user"
PORT="${GEMMA_STUDIO_PORT:-8420}"
APP_VERSION="$(cat "${APP_DIR}/VERSION" 2>/dev/null || echo '5.0.0')"

if [[ -t 1 ]]; then
  C_BOLD=$'\033[1m'; C_CYAN=$'\033[36m'; C_GREEN=$'\033[32m'; C_DIM=$'\033[2m'; C_RESET=$'\033[0m'
else
  C_BOLD=""; C_CYAN=""; C_GREEN=""; C_DIM=""; C_RESET=""
fi

step() { printf "\n%s[%s]%s %s%s%s\n" "${C_CYAN}" "$1" "${C_RESET}" "${C_BOLD}" "$2" "${C_RESET}"; }

if [[ -d "${INSTALL_DIR}/backend" ]]; then
  PREV_VER="$(cat "${INSTALL_DIR}/VERSION" 2>/dev/null || echo 'previous')"
  printf "\n%s🔄 Gemma Studio Updater (%s → v%s)%s\n" "${C_BOLD}${C_CYAN}" "${PREV_VER}" "${APP_VERSION}" "${C_RESET}"
else
  printf "\n%s✦ Gemma Studio v%s — Native Linux Installer (Ubuntu & Fedora)%s\n" "${C_BOLD}${C_CYAN}" "${APP_VERSION}" "${C_RESET}"
fi
printf "%s  Native Linux desktop app for local Gemma + Cloud Gemini%s\n" "${C_DIM}" "${C_RESET}"

step "1/6" "Preparing directories & workspace folders"
mkdir -p "${INSTALL_DIR}" "${INSTALL_DIR}/scripts" "${BIN_DIR}" "${DESKTOP_APPS_DIR}" "${ICON_SVG_DIR}" "${ICON_PNG_DIR}" "${SYSTEMD_DIR}"
mkdir -p "${HOME}/Workspace/Gemini_Inbox" "${HOME}/Workspace/Gemma_CAD" "${HOME}/Workspace/Gemma_Exports"

step "2/6" "Installing application files (preserving chats, settings & OAuth tokens)"
rm -rf "${INSTALL_DIR}/backend" "${INSTALL_DIR}/frontend" "${INSTALL_DIR}/assets" "${INSTALL_DIR}/scripts"
rm -f "${INSTALL_DIR}/desktop_app.py" "${INSTALL_DIR}/install-gui.py" "${INSTALL_DIR}/updater.py"
mkdir -p "${INSTALL_DIR}/scripts"
cp -r "${APP_DIR}/backend" "${INSTALL_DIR}/"
cp -r "${APP_DIR}/frontend" "${INSTALL_DIR}/"
cp -r "${APP_DIR}/assets" "${INSTALL_DIR}/"
cp "${APP_DIR}/gemma_studio_app.py" "${INSTALL_DIR}/"
cp "${APP_DIR}/gemma_studio_installer.py" "${INSTALL_DIR}/"
cp "${APP_DIR}/gemma_studio_updater.py" "${INSTALL_DIR}/"
cp "${APP_DIR}/gemma_studio_theme.py" "${INSTALL_DIR}/"
cp "${APP_DIR}/hardware_advisor.py" "${INSTALL_DIR}/"
cp "${APP_DIR}/gemma_studio_quickask.py" "${INSTALL_DIR}/"
cp "${APP_DIR}/VERSION" "${INSTALL_DIR}/"
cp "${APP_DIR}/requirements.txt" "${INSTALL_DIR}/"
cp "${APP_DIR}/update-manifest.json" "${INSTALL_DIR}/"
cp "${APP_DIR}/scripts/"*.sh "${INSTALL_DIR}/scripts/"

if [[ ! -f "${INSTALL_DIR}/update_config.json" && -f "${APP_DIR}/update_config.json" ]]; then
  cp "${APP_DIR}/update_config.json" "${INSTALL_DIR}/update_config.json"
fi

chmod +x "${INSTALL_DIR}/gemma_studio_app.py" "${INSTALL_DIR}/gemma_studio_quickask.py" "${INSTALL_DIR}/gemma_studio_installer.py" "${INSTALL_DIR}/gemma_studio_updater.py" \
  "${INSTALL_DIR}/scripts/"*.sh

step "3/6" "Setting up isolated Python virtual environment (with system GTK/WebKit access)"
if [[ "${CLEAN_VENV}" -eq 1 && -d "${INSTALL_DIR}/venv" ]]; then
  rm -rf "${INSTALL_DIR}/venv"
fi
if [[ ! -d "${INSTALL_DIR}/venv" ]]; then
  python3 -m venv --system-site-packages "${INSTALL_DIR}/venv"
else
  if grep -q "include-system-site-packages = false" "${INSTALL_DIR}/venv/pyvenv.cfg" 2>/dev/null; then
    sed -i 's/include-system-site-packages = false/include-system-site-packages = true/' "${INSTALL_DIR}/venv/pyvenv.cfg"
  fi
fi
"${INSTALL_DIR}/venv/bin/pip" install --quiet --upgrade pip
"${INSTALL_DIR}/venv/bin/pip" install --quiet -r "${INSTALL_DIR}/requirements.txt"

step "4/6" "Installing unified GNOME icons, app launchers & optional Desktop shortcuts"
cp "${INSTALL_DIR}/assets/gemma-studio.svg" "${ICON_SVG_DIR}/gemma-studio.svg"
cp "${INSTALL_DIR}/assets/gemma-studio.png" "${ICON_PNG_DIR}/gemma-studio.png"
for ic in installer updater runner tuner uninstaller; do
  if [[ -f "${INSTALL_DIR}/assets/icons/${ic}.svg" ]]; then
    cp "${INSTALL_DIR}/assets/icons/${ic}.svg" "${ICON_SVG_DIR}/gemma-studio-${ic}.svg"
  fi
  if [[ -f "${INSTALL_DIR}/assets/icons/${ic}.png" ]]; then
    cp "${INSTALL_DIR}/assets/icons/${ic}.png" "${ICON_PNG_DIR}/gemma-studio-${ic}.png"
  fi
done

# Native app launcher script
cat > "${BIN_DIR}/gemma-studio" <<EOF
#!/usr/bin/env bash
set -euo pipefail
export GEMMA_STUDIO_PORT="${PORT}"
export GEMMA_STUDIO_DATA_DIR="${INSTALL_DIR}"
export PYTHONDONTWRITEBYTECODE=1

if command -v systemctl >/dev/null 2>&1; then
  if ! systemctl --user is-active --quiet gemma-studio.service; then
    systemctl --user start gemma-studio.service || true
  fi
fi

exec "${INSTALL_DIR}/venv/bin/python" -O "${INSTALL_DIR}/gemma_studio_app.py"
EOF
chmod +x "${BIN_DIR}/gemma-studio"


# Quick-Ask mini overlay launcher + optional GNOME Super+Shift+G hotkey
cat > "${BIN_DIR}/gemma-studio-quickask" <<EOF
#!/usr/bin/env bash
set -euo pipefail
export GEMMA_STUDIO_PORT="${PORT}"
export GEMMA_STUDIO_DATA_DIR="${INSTALL_DIR}"
export PYTHONDONTWRITEBYTECODE=1
exec python3 "${INSTALL_DIR}/gemma_studio_quickask.py"
EOF
chmod +x "${BIN_DIR}/gemma-studio-quickask"

if command -v gsettings >/dev/null 2>&1 && gsettings list-schemas 2>/dev/null | grep -qx "org.gnome.settings-daemon.plugins.media-keys"; then
  python3 - "${BIN_DIR}/gemma-studio-quickask" <<'PYEOF' || true
import ast, subprocess, sys
cmd = sys.argv[1]
base = "org.gnome.settings-daemon.plugins.media-keys"
key_path = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/gemma-quickask/"
try:
    cur = subprocess.check_output(["gsettings", "get", base, "custom-keybindings"], text=True).strip()
    items = [] if cur in ("@as []", "[]", "") else list(ast.literal_eval(cur))
    if key_path not in items:
        items.append(key_path)
        subprocess.run(["gsettings", "set", base, "custom-keybindings", str(items)], check=False)
    kb = f"{base}.custom-keybinding:{key_path}"
    subprocess.run(["gsettings", "set", kb, "name", "Gemma Quick-Ask"], check=False)
    subprocess.run(["gsettings", "set", kb, "command", cmd], check=False)
    subprocess.run(["gsettings", "set", kb, "binding", "<Super><Shift>g"], check=False)
except Exception:
    pass
PYEOF
fi

# Standalone Online/Local Updater launcher script
cat > "${BIN_DIR}/gemma-studio-updater" <<EOF
#!/usr/bin/env bash
set -euo pipefail
export GEMMA_STUDIO_DATA_DIR="${INSTALL_DIR}"
export PYTHONDONTWRITEBYTECODE=1
exec python3 "${INSTALL_DIR}/gemma_studio_installer.py" --mode=updater
EOF
chmod +x "${BIN_DIR}/gemma-studio-updater"

# App Grid launcher for Gemma Studio (exact match with GLib.set_prgname('gemma-studio'))
cat > "${DESKTOP_APPS_DIR}/gemma-studio.desktop" <<EOF
[Desktop Entry]
Name=Gemma Studio
GenericName=Native Local Gemma & Gemini Workspace
Comment=Native Linux desktop application for local Ollama Gemma models & Cloud Gemini
Exec=${BIN_DIR}/gemma-studio
Icon=${ICON_PNG_DIR}/gemma-studio.png
Terminal=false
Type=Application
Categories=Development;Utility;Network;
Keywords=gemma;ollama;ai;llm;gemini;cad;freecad;
StartupNotify=true
StartupWMClass=gemma-studio
EOF
chmod +x "${DESKTOP_APPS_DIR}/gemma-studio.desktop"

# App Grid launcher for Gemma Studio Updater
cat > "${DESKTOP_APPS_DIR}/gemma-studio-updater.desktop" <<EOF
[Desktop Entry]
Name=Gemma Studio Updater
GenericName=Check & Install Gemma Studio Updates
Comment=Check online for new Gemma Studio releases or apply a local .zip update
Exec=${BIN_DIR}/gemma-studio-updater
Icon=${ICON_PNG_DIR}/gemma-studio-updater.png
Terminal=false
Type=Application
Categories=System;Utility;
Keywords=gemma;update;upgrade;
StartupNotify=true
StartupWMClass=gemma-studio-updater
EOF
chmod +x "${DESKTOP_APPS_DIR}/gemma-studio-updater.desktop"

# Optional Desktop icons
if [[ "${ADD_DESKTOP_ICON}" -eq 1 && -d "${USER_DESKTOP_DIR}" ]]; then
  cp "${DESKTOP_APPS_DIR}/gemma-studio.desktop" "${USER_DESKTOP_DIR}/Gemma-Studio.desktop"
  chmod +x "${USER_DESKTOP_DIR}/Gemma-Studio.desktop"
  command -v gio >/dev/null 2>&1 && gio set "${USER_DESKTOP_DIR}/Gemma-Studio.desktop" metadata::trusted true 2>/dev/null || true
  echo "  • Added Desktop icon: ${USER_DESKTOP_DIR}/Gemma-Studio.desktop"
fi

if [[ "${ADD_UPDATER_ICON}" -eq 1 && -d "${USER_DESKTOP_DIR}" ]]; then
  cp "${DESKTOP_APPS_DIR}/gemma-studio-updater.desktop" "${USER_DESKTOP_DIR}/Gemma-Studio-Updater.desktop"
  chmod +x "${USER_DESKTOP_DIR}/Gemma-Studio-Updater.desktop"
  command -v gio >/dev/null 2>&1 && gio set "${USER_DESKTOP_DIR}/Gemma-Studio-Updater.desktop" metadata::trusted true 2>/dev/null || true
  echo "  • Added Desktop icon: ${USER_DESKTOP_DIR}/Gemma-Studio-Updater.desktop"
fi

step "5/6" "Configuring low-overhead systemd user service"
BIND_HOST="${GEMMA_STUDIO_HOST:-0.0.0.0}"

cat > "${SYSTEMD_DIR}/gemma-studio.service" <<EOF
[Unit]
Description=Gemma Studio Local Backend Service
After=network-online.target

[Service]
Type=simple
WorkingDirectory=${INSTALL_DIR}
Environment=GEMMA_STUDIO_HOST=${BIND_HOST}
Environment=GEMMA_STUDIO_PORT=${PORT}
Environment=GEMMA_STUDIO_DATA_DIR=${INSTALL_DIR}
Environment=PYTHONDONTWRITEBYTECODE=1
Nice=10
IOSchedulingClass=best-effort
IOSchedulingPriority=6
MemoryMax=512M
ExecStart=${INSTALL_DIR}/venv/bin/python -O -m backend.main
Restart=on-failure
RestartSec=2

[Install]
WantedBy=default.target
EOF

if command -v systemctl >/dev/null 2>&1; then
  if [[ -x "${INSTALL_DIR}/venv/bin/python" ]]; then
  GEMMA_STUDIO_DATA_DIR="${INSTALL_DIR}" "${INSTALL_DIR}/venv/bin/python" -m backend.config_migrator --cleanup-downloads >/dev/null 2>&1 || true
fi
systemctl --user daemon-reload
  systemctl --user enable gemma-studio.service >/dev/null 2>&1 || true
  systemctl --user restart gemma-studio.service
fi

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "${DESKTOP_APPS_DIR}" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f -t "${HOME}/.local/share/icons/hicolor" >/dev/null 2>&1 || true
fi

# v12.3.4: Automatically open LAN pairing ports (8420/tcp, 8421/tcp, 48420/udp) on firewalld/ufw
if [[ "${GEMMA_SKIP_FIREWALL:-0}" != "1" && -x "${INSTALL_DIR}/venv/bin/python" ]]; then
  PYTHONPATH="${INSTALL_DIR}/app:${PYTHONPATH:-}" GEMMA_STUDIO_DATA_DIR="${INSTALL_DIR}" "${INSTALL_DIR}/venv/bin/python" -m backend.firewall_setup --apply || true
fi

step "6/6" "Verifying live backend health"
READY=0
for _ in $(seq 1 25); do
  if curl -fsS "http://127.0.0.1:${PORT}/api/health" >/dev/null 2>&1; then
    READY=1
    break
  fi
  sleep 0.2
done

if [[ "${TUNE_OLLAMA}" -eq 1 ]]; then
  "${INSTALL_DIR}/scripts/gemma-studio-tune.sh"
fi

printf "\n%s✓ Gemma Studio v%s ready!%s\n" "${C_GREEN}${C_BOLD}" "${APP_VERSION}" "${C_RESET}"
if [[ "${READY}" -eq 1 ]]; then
  printf "  • Backend:        %sHealthy (127.0.0.1:%s)%s\n" "${C_CYAN}" "${PORT}" "${C_RESET}"
else
  printf "  • Backend:        Will auto-start cleanly inside the native app window\n"
fi
printf "  • Launch App:     GNOME App Grid → %sGemma Studio%s (or run: %sgemma-studio%s)\n" "${C_BOLD}" "${C_RESET}" "${C_BOLD}" "${C_RESET}"
printf "  • Check Updates:  GNOME App Grid → %sGemma Studio Updater%s (or run: %sgemma-studio-updater%s)\n\n" "${C_BOLD}" "${C_RESET}" "${C_BOLD}" "${C_RESET}"

# v10.3.0: Register Linux / Bazzite system-update auto-update hook (no sudo required)
if [[ "${GEMMA_NO_AUTOUPDATE_HOOK:-0}" != "1" && -f "${SCRIPT_DIR:-$(dirname "${BASH_SOURCE[0]}")}/install-linux-autoupdate-hook.sh" ]]; then
  bash "${SCRIPT_DIR:-$(dirname "${BASH_SOURCE[0]}")}/install-linux-autoupdate-hook.sh" || true
fi
