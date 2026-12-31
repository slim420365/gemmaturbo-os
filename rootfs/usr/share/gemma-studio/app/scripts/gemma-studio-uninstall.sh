#!/usr/bin/env bash
set -euo pipefail

APP_NAME="gemma-studio"
INSTALL_DIR="${HOME}/.local/share/${APP_NAME}"
USER_DESKTOP_DIR="$(xdg-user-dir DESKTOP 2>/dev/null || echo "${HOME}/Desktop")"
PURGE="${1:-}"

if command -v systemctl >/dev/null 2>&1; then
  systemctl --user disable --now gemma-studio.service 2>/dev/null || true
  rm -f "${HOME}/.config/systemd/user/gemma-studio.service"
  systemctl --user daemon-reload 2>/dev/null || true
fi

rm -f "${HOME}/.local/bin/gemma-studio" "${HOME}/.local/bin/gemma-studio-updater"
rm -f "${HOME}/.local/share/applications/gemma-studio.desktop" "${HOME}/.local/share/applications/gemma-studio-updater.desktop"
rm -f "${USER_DESKTOP_DIR}/Gemma-Studio.desktop" "${USER_DESKTOP_DIR}/Gemma-Studio-Updater.desktop"
rm -f "${HOME}/.local/share/icons/hicolor/scalable/apps/gemma-studio"*.svg
rm -f "${HOME}/.local/share/icons/hicolor/256x256/apps/gemma-studio"*.png

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "${HOME}/.local/share/applications" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f -t "${HOME}/.local/share/icons/hicolor" >/dev/null 2>&1 || true
fi

if [[ "${PURGE}" == "--purge" ]]; then
  rm -rf "${INSTALL_DIR}"
  echo "✓ Gemma Studio and all local chat history removed."
else
  rm -rf "${INSTALL_DIR}/backend" "${INSTALL_DIR}/frontend" "${INSTALL_DIR}/assets" \
         "${INSTALL_DIR}/scripts" "${INSTALL_DIR}/venv" "${INSTALL_DIR}/requirements.txt" \
         "${INSTALL_DIR}/gemma_studio_app.py" "${INSTALL_DIR}/gemma_studio_installer.py" "${INSTALL_DIR}/gemma_studio_updater.py"
  echo "✓ Gemma Studio removed. Chat history preserved at ${INSTALL_DIR}/history.db (run with --purge to delete)."
fi
