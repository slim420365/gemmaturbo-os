# GemmaTurbo OS v6.4.3

Independent, open-source **ARM64 Fedora 44 bootc** Linux operating system built for the **AYN Thor** (Qualcomm QCS8550 / Snapdragon 8 Gen 2, Adreno 740 Turnip GPU, dual OLED displays, WCN7850 Wi-Fi 7 + Bluetooth 5.3).

## Container Image (GHCR)

    sudo bootc switch ghcr.io/slim420365/gemmaturbo-os:latest

Pinned release tag: `ghcr.io/slim420365/gemmaturbo-os:v6.4.3`

## What's Inside v6.4.3
- **Independent Fedora 44 ARM64 bootc Base**: Atomic A/B image updates with automatic rollback safety.
- **AYN Thor Early-Boot Initramfs**: Dynamically baked QCS8550 UFS (`ufs_qcom`), SM8550 clock/RPMH/PHY, Adreno `msm`, and dual OLED panel drivers.
- **OpenABL v1.2 Boot Image Pipeline**: Single-gzip verified ARM64 Image + `qcs8550-ayn-thor.dtb` builder (`gemmaturbo-bootimg-update`) with automatic ESP space guard.
- **Unified GemmaTurbo System Updater**: One-click OS (`bootc`), embedded **Gemma Studio v12.19.3**, Decky `GemmaTurbo Control`, Flatpak, Steam Client (`/usr/bin/steamos-update` shim), and **Auto-Audit Storage Hygiene**.
- **Dual-Screen Handheld Experience**: Top OLED Gamescope/Plasma + Bottom OLED **GemmaTurbo Bottom Deck** control & AI companion.

## Companion Suite
Desktop & mesh tools live in [slim420365/gemma-suite](https://github.com/slim420365/gemma-suite) (`v12.19.3`).
