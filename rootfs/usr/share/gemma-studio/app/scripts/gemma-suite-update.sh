#!/usr/bin/env bash
# Gemma Suite v10.3.0 — One-Command System + Gemma Studio + Node Overlay Updater
# Runs your Linux package manager / topgrade update, then updates Gemma Studio & Node Overlay.

if command -v ujust >/dev/null 2>&1; then
  echo "[1/3] Running Bazzite/Universal Blue system update (ujust update)..."
  ujust update || true
elif command -v topgrade >/dev/null 2>&1; then
  echo "[1/3] Running topgrade..."
  topgrade || true
elif command -v dnf >/dev/null 2>&1; then
  echo "[1/3] Running dnf upgrade..."
  sudo dnf upgrade -y || true
elif command -v apt >/dev/null 2>&1; then
  echo "[1/3] Running apt update && upgrade..."
  sudo apt update && sudo apt upgrade -y || true
elif command -v pacman >/dev/null 2>&1; then
  echo "[1/3] Running pacman -Syu..."
  sudo pacman -Syu --noconfirm || true
fi

if command -v gemma-studio-auto-update >/dev/null 2>&1; then
  echo "[2/3] Checking Gemma Studio updates..."
  gemma-studio-auto-update || true
fi

if [ -x "$HOME/.local/share/gemma-node/gemma-node-auto-update.sh" ]; then
  echo "[3/3] Checking Gemma Node Overlay updates..."
  "$HOME/.local/share/gemma-node/gemma-node-auto-update.sh" || true
fi
echo "All updates complete."
