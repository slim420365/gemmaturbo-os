# GemmaTurbo OS v2.7.0 (ARM64)

## Choose Your Base OS: Alpine vs. Armada OS

| Base OS | Best For | Why Pick It |
| --- | --- | --- |
| **Alpine Linux** *(GemmaTurbo OS default)* | **Salvaging old or spare hardware** into a dedicated, headless AI accelerator | Tiny footprint, ultra-low RAM/CPU overhead, OpenRC boot, auto-updates via `gemma-node-auto-update.sh` (cron/OpenRC). |
| **Armada OS** *(gaming handheld option)* | **Gaming handhelds** you want to use as **both a Steam handheld and an AI accelerator** | Best option for handheld gaming: keeps native GPU/Vulkan drivers, Gamescope, and Steam intact while `gemma-mode ai` / `gemma-mode game` switches cleanly and frees 100% of VRAM/RAM for games. |


OS-neutral companion OS profile and full-parity **12-file universal node overlay** for **Gemma Suite v9.13.0** (Studio v9.13.0 + Bench v4.3.0).

## Basic Users (Quick Start)
1. Download `gemma-node-overlay-v9.13.0.tar.gz` (or `gemmaturbo-os-v2.7.0-arm64.zip`).
2. Extract it on your device and start the node agent:
   - **Linux / ARM64:** `bash mesh-node/Launch-Node-Linux.sh`
   - **macOS:** `./mesh-node/Launch-Node-macOS.command`
   - **Windows:** `mesh-node\Launch-Node-Windows.bat`
   - **Android / Termux:** `bash mesh-node/Launch-Node-Termux.sh`
3. Pair it with your main Gemma Studio host using the 6-digit code shown in **Quick Setup -> Add a Device**.

## Power Users (Headless, Ethernet & Auto-Start)
- **Retired 4-8 GB PC / E-Waste Node:** `bash mesh-node/setup-ewaste-node.sh <HOST_IP:8420> <6_DIGIT_CODE>`
- **Direct PC-to-PC Ethernet (`10.88.0.0/24`):**
  - Host: `sudo bash mesh-node/setup-direct-ethernet.sh host <IFACE> 10.88.0.1/24`
  - Node: `sudo bash mesh-node/setup-direct-ethernet.sh node <IFACE> 10.88.0.2/24`
- **Auto-start after reboot:** `python3 mesh-node/gemma_node_agent.py --install-service` (Linux `systemd --user`, macOS `launchd`, Windows prints `schtasks` command)
- **Thermal & Fan Safety:** Reads Linux `/sys/class/hwmon` fan RPM/PWM and `/sys/class/thermal` with safe bounds; degrades cleanly on macOS and Windows.

## Assets
- `gemmaturbo-os-v2.7.0-arm64.zip` — Full ARM64 profile synced with all 12 `mesh-node/` files + `arm64-os/devices/generic-arm64.json`
- `gemma-node-overlay-v9.13.0.tar.gz` — Byte-for-byte mirror of Gemma Studio v9.13.0's `mesh-node/`
- `GemmaTurbo-OS-v2.7.0-Build-and-Multi-Device-Guide.pdf` — Simple Basic + Power User setup guide
