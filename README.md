# GemmaTurbo OS v2.6.0-arm64 — OS-Neutral ARM64 Companion OS Profile & Universal Node Overlay

Companion repository for **Gemma Suite v9.6.3** (`https://github.com/slim420365/gemma-suite`). Kept separate so ARM64 companion OS profile releases never interfere with Gemma Studio's `/releases/latest` auto-updater feed.

## What's New in v2.6.0-arm64

- **OS-Neutral ARM64 Companion OS Profile** — Replaces legacy device-specific naming with a unified `arm64` companion OS profile designed for Gemma Suite v9.6.3 multi-device deployments.
- **Universal Node Compatibility** — Supports ARM64 Linux and Android companion devices alongside desktop Gemma Studio hosts in an additive A/B/C/D...N mesh.

## Compatibility Table

| Target Profile | Architecture | Download / Overlay | Status |
| :--- | :--- | :--- | :--- |
| **GemmaTurbo OS Companion Profile** | `arm64` | `v2.6.0-arm64` (OS-neutral profile) | Ready |
| **Any ARM64 Linux Device** *(ROCKNIX, Armbian, postmarketOS)* | Universal (`arm64`) | `gemma-node-overlay-v8.5.0.tar.gz` | Ready |
| **Any Android Handheld, Phone, or Tablet** | Universal (`arm64`) | `gemma-node-overlay-v8.5.0.tar.gz` → `Launch-Node-Termux.sh` | Ready (zero flashing) |

> **Important:** Always verify that any bare-metal `.img.xz` image matches your target hardware profile. When in doubt, use the universal tarball or Termux setup for zero-flash deployment.

## Boot Controls (Typical ARM64 Handheld / Dual-Boot Devices)
- **Power + Volume Down:** Opens the bootloader menu to switch default boot mode between the host OS and **Linux / Loader**.
- **Power + Volume Up:** One-time boot override back to the host OS without changing your default setting.
