# GemmaTurbo OS v4.3.4 (Matched to Gemma Suite v12.3.4)

Turn an ARM64 Linux gaming handheld (Armada OS) into a dual-mode **Game Mode <-> Full-Fat AI Workstation & Mesh Accelerator** — 100% confined to `$HOME` on your microSD card. Never touches internal Android/eMMC partitions.

## Release Assets (`v4.3.4`)
- **`gemmaturbo-os-v4.3.4-arm64.zip`** (`.sha256`) — Complete GemmaTurbo OS package with top-level clickable **`Install-GemmaTurbo-OS.desktop`** and **`Install-GemmaTurbo-OS.sh`**
- **`gemma-node-overlay-v12.3.4.tar.gz`** (`.sha256`) — Matched Gemma Suite v12.3.4 mesh-node & ARM64 overlay
- **`GemmaTurbo-OS-v4.3.4-Handbook.pdf`** — Complete setup, mode-switching, dual-screen deck, and troubleshooting handbook

## One-Click Install on Fresh Armada OS
1. Boot Armada OS, connect to Wi-Fi, and open **Desktop Mode**.
2. Download **`gemmaturbo-os-v4.3.4-arm64.zip`** from this release and extract it.
3. Double-click **`Install-GemmaTurbo-OS.desktop`** (or run `bash ./Install-GemmaTurbo-OS.sh`) — one-shot setup installs GemmaTurbo OS, Full-Fat Gemma Studio, Top & Bottom Screen Gaming/AI integration, **Decky Loader**, **CSS Loader**, and **8 matched GemmaTurbo Steam themes**.
4. Wait for completion (install output is automatically logged to `~/.local/share/gemma-suite/logs/install-gemmaturbo-os.log`).
5. Switch back to **Armada OS Game Mode** and launch **GemmaTurbo AI Mode** from your Steam Library.

## Console CLI & Instant Troubleshooting
```bash
# Run health check
sh ~/.local/share/gemma-node/arm64-os/gemmaturbo-ctl.sh doctor

# Record an instant bug report
sh ~/.local/share/gemma-node/arm64-os/gemmaturbo-ctl.sh report "Describe what happened"

# Export a secret-redacted diagnostic bundle to ~/Downloads/
sh ~/.local/share/gemma-node/arm64-os/gemmaturbo-ctl.sh export-logs

# Restore stock Armada OS cleanly (keeps models & data safe)
sh ~/.local/share/gemma-node/arm64-os/gemmaturbo-ctl.sh reset-armada
```
