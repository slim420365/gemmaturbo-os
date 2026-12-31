# GemmaTurbo OS v5.0.0 — AYN Thor Native `bootc` Edition

A custom derived atomic Linux OS image built directly `FROM ghcr.io/armada-os/armada:beta` (Fedora 44 ARM64, Kernel 7.2.6, Turnip Adreno 740 Vulkan 1.4), engineered specifically for the **AYN Thor (SM8550)** dual-screen handheld.

## What's Baked Into the OS Image
- **Native Qt6 / PySide6 QtWebEngine Standalone App (`/usr/bin/gemmaturbo-studio`)**: Zero Firefox, zero Flatpak browser quirks. Desktop Mode and Steam Game Mode share one persistent profile (`~/.local/share/gemma-studio/webengine-profile`), one Setup Wizard, and one unified backend (`gemma-studio.service` on `:8420`).
- **Native Thor Dual-Screen Bottom AI Deck (`/usr/bin/gemmaturbo-bottom-deck`)**: Runs directly on `DSI-1` via `/usr/bin/armada-run-bottom` in Game Mode (or positioned on `DSI-1` in Plasma Desktop Mode) with live SM8550 CPU/GPU/Fan/Battery/RAM/Tailscale telemetry and one-tap mode switching.
- **Pre-baked Ollama ARM64 + Adreno 740 Vulkan Toggle**: `/usr/bin/ollama` + prebuilt `/usr/lib/gemma-studio-venv` baked straight into `/usr/`.
- **Native Decky Integration (via Armada's `armada-decky-sync.service`)**: Pre-seeds `CSS Loader`, `Animation Changer`, and the Thor-native **GemmaTurbo Control** QAM plugin into `~/homebrew/plugins/`.
- **Clean Themes & 1080p60 Boot/Close Movies**: Automatically seeds `Armada-System-UI` (v1.5.1), `Clean-Console-Home` (v1.5.0), and GemmaTurbo Boot/Close `.webm` animations while permanently removing `Gemma-Active-Theme`.
- **8-Zone Joystick RGB AI Sync (`gemmaturbo-rgb-daemon.service`)**: Drives `/sys/class/leds/rgb:{l1..l4,r1..r4}` (Emerald = Ready, Cyan pulse = Thinking, Amber = Accelerator Node) and restores your Armada RGB profile on exit.
- **Clamshell Headless Accelerator Guard (`gemmaturbo-lid-guard.service`)**: Watches `gpio-keys-lid` (`SW_LID`) so closing the Thor lid in Accelerator Node mode keeps Ollama serving over LAN/Tailscale while blanking both DSI panels.

## Step 1 — Push to GitHub & Build on Native ARM64
1. Extract this archive into your `slim420365/gemmaturbo-os` repo (or a new repo) and push to `main`.
2. GitHub Actions (`.github/workflows/build-bootc.yml`) builds the image natively on `ubuntu-24.04-arm` and pushes it to `ghcr.io/slim420365/gemmaturbo-os:latest`.
3. In GitHub → Packages → `gemmaturbo-os` → **Package settings**, set visibility to **Public** so your Thor can pull it without a token.

## Step 2 — Rebase Your AYN Thor (1 Command)
```bash
sudo bootc switch ghcr.io/slim420365/gemmaturbo-os:latest && systemctl reboot
```

## Updating or Rolling Back Anytime
- **Update to latest build:** `gemmaturbo-os-update`
- **Instant 1-reboot rollback to stock Armada OS:** `gemmaturbo-os-update rollback && systemctl reboot`

## Companion Fedora iMac Fix
Run `python3 extras/fedora-imac-fix/fix-fedora-imac-launchers.py` on your Fedora iMac to enable Flatpak Chrome `--app=` standalone windows and stop the Updater spinning cursor.
