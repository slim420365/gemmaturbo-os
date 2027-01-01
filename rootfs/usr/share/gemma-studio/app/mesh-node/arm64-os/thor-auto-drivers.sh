#!/bin/sh
# Gemma Suite v10.3.0 — Automatic Driver & Runtime Installer (Game + AI)
# Detects OS package manager (apk / apt / dnf / rpm-ostree / pacman) and installs
# all required Vulkan/Turnip, Gamescope, MangoHud, x86->ARM64 translation & AI runtime packages.
# Usage:
#   thor-auto-drivers.sh          # Check & install all missing Game + AI packages
#   thor-auto-drivers.sh --check  # Audit only (no installs)
#   thor-auto-drivers.sh --json   # JSON status report for Visual Package Manager
#   thor-auto-drivers.sh --install PKG  # Install a single curated package
#   thor-auto-drivers.sh --remove PKG   # Remove a single curated package
set -eu

CHECK_ONLY=0
JSON_OUT=0
SINGLE_ACT=""
SINGLE_PKG=""

case "${1:-}" in
  --check) CHECK_ONLY=1 ;;
  --json)  CHECK_ONLY=1; JSON_OUT=1 ;;
  --install) SINGLE_ACT="install"; SINGLE_PKG="${2:-}" ;;
  --remove)  SINGLE_ACT="remove";  SINGLE_PKG="${2:-}" ;;
esac

detect_pm() {
  for p in apk apt-get rpm-ostree dnf pacman; do
    if command -v "$p" >/dev/null 2>&1; then
      echo "$p"
      return 0
    fi
  done
  echo "none"
}

PM="$(detect_pm)"
SUDO=""
[ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null 2>&1 && SUDO="sudo"

# Core Game + AI package list (friendly names verified by command or pm query)
CORE_PKGS="python3 curl git tar unzip zstd vulkan-tools mangohud gamescope gamemode box64 fex-emu flatpak htop tmux"

is_installed() {
  pkg="$1"
  case "$pkg" in
    vulkan-tools) command -v vulkaninfo >/dev/null 2>&1 && return 0 ;;
    fex-emu)      command -v FEXLoader >/dev/null 2>&1 && return 0 ;;
    gamemode)     command -v gamemoderun >/dev/null 2>&1 && return 0 ;;
    *)            command -v "$pkg" >/dev/null 2>&1 && return 0 ;;
  esac
  case "$PM" in
    apk)    apk info -e "$pkg" >/dev/null 2>&1 ;;
    apt-get) dpkg -s "$pkg" >/dev/null 2>&1 ;;
    pacman) pacman -Qi "$pkg" >/dev/null 2>&1 ;;
    dnf|rpm-ostree) rpm -q "$pkg" >/dev/null 2>&1 ;;
    *)      return 1 ;;
  esac
}

install_pkg() {
  pkg="$1"
  case "$PM" in
    apk)        $SUDO apk add --no-cache "$pkg" ;;
    apt-get)    $SUDO apt-get install -y "$pkg" ;;
    pacman)     $SUDO pacman -S --needed --noconfirm "$pkg" ;;
    dnf)        $SUDO dnf install -y "$pkg" ;;
    rpm-ostree) $SUDO rpm-ostree install --idempotent "$pkg" ;;
    *)          echo "[WARN] Unsupported package manager ($PM)"; return 1 ;;
  esac
}

remove_pkg() {
  pkg="$1"
  case "$PM" in
    apk)        $SUDO apk del "$pkg" ;;
    apt-get)    $SUDO apt-get remove -y "$pkg" ;;
    pacman)     $SUDO pacman -R --noconfirm "$pkg" ;;
    dnf)        $SUDO dnf remove -y "$pkg" ;;
    rpm-ostree) $SUDO rpm-ostree uninstall "$pkg" ;;
    *)          echo "[WARN] Unsupported package manager ($PM)"; return 1 ;;
  esac
}

if [ -n "$SINGLE_ACT" ] && [ -n "$SINGLE_PKG" ]; then
  if [ "$SINGLE_ACT" = "install" ]; then
    install_pkg "$SINGLE_PKG"
  else
    remove_pkg "$SINGLE_PKG"
  fi
  exit $?
fi

if [ "$JSON_OUT" -eq 1 ]; then
  python3 - "$PM" "$CORE_PKGS" << 'PYEOF'
import json, shutil, subprocess, sys
pm = sys.argv[1]
pkgs = sys.argv[2].split()
items = []
for p in pkgs:
    cmd = {"vulkan-tools": "vulkaninfo", "fex-emu": "FEXLoader", "gamemode": "gamemoderun"}.get(p, p)
    installed = shutil.which(cmd) is not None
    if not installed and pm == "apk":
        installed = subprocess.run(["apk", "info", "-e", p], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    elif not installed and pm == "apt-get":
        installed = subprocess.run(["dpkg", "-s", p], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    elif not installed and pm == "pacman":
        installed = subprocess.run(["pacman", "-Qi", p], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    elif not installed and pm in ("dnf", "rpm-ostree"):
        installed = subprocess.run(["rpm", "-q", p], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    cat = "game" if p in ("vulkan-tools", "mangohud", "gamescope", "gamemode", "box64", "fex-emu") else ("ai" if p in ("python3", "zstd", "git") else "system")
    items.append({"name": p, "category": cat, "installed": installed})
print(json.dumps({"pm": pm, "packages": items, "missing": sum(1 for x in items if not x["installed"])}))
PYEOF
  exit 0
fi

echo "[AutoDrivers] Package manager: $PM"
if [ "$PM" = "none" ]; then
  echo "[WARN] No supported package manager found."
  exit 0
fi

# Refresh index once before installs
if [ "$CHECK_ONLY" -eq 0 ]; then
  case "$PM" in
    apk)     $SUDO apk update || true ;;
    apt-get) $SUDO apt-get update || true ;;
    pacman)  $SUDO pacman -Sy || true ;;
    *)       true ;;
  esac
fi

# Hardware-specific Vulkan/Freedreno driver packages
EXTRA_DRIVERS=""
case "$PM" in
  apk)     EXTRA_DRIVERS="mesa-vulkan-freedreno mesa-dri-gallium vulkan-loader" ;;
  apt-get) EXTRA_DRIVERS="mesa-vulkan-drivers libvulkan1 libgomp1" ;;
  pacman)  EXTRA_DRIVERS="vulkan-freedreno vulkan-icd-loader mesa" ;;
  dnf|rpm-ostree) EXTRA_DRIVERS="mesa-vulkan-drivers vulkan-loader" ;;
esac

MISSING=0
for pkg in $EXTRA_DRIVERS $CORE_PKGS; do
  if is_installed "$pkg"; then
    echo "  [OK] $pkg"
  else
    MISSING=$((MISSING + 1))
    if [ "$CHECK_ONLY" -eq 1 ]; then
      echo "  [MISSING] $pkg"
    else
      echo "  [INSTALL] $pkg ..."
      install_pkg "$pkg" || echo "  [SKIP] $pkg not available in current repo"
    fi
  fi
done

echo "[AutoDrivers] Done (missing before run: $MISSING)."
