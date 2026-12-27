# GemmaTurbo OS v2.6.0 (ARM64)

Companion ARM64 Linux compute-node overlay and OS profile for **Gemma Suite v9.7.0**.

## Release Assets
- **OS Profile:** `gemmaturbo-os-v2.6.0-arm64.zip` (13,286 B · `08cc34b3cfd0cbac9704e66b38feb394e24459a078de6ab1780be3efc27bc477`)
- **Node Overlay (v9.7.0 parity):** `gemma-node-overlay-v9.7.0.tar.gz` (11,759 B · `08a61988451ee6444a422e64e1f080bf8615197818144e6d6c712d39dd033010`)
- **Build & Multi-Device Guide:** `GemmaTurbo-OS-v2.6.0-Build-and-Multi-Device-Guide.pdf` (OS-neutral, v9.7.0 parity)

## Quick Join
Extract `gemma-node-overlay-v9.7.0.tar.gz` and run `gemma_node_agent.py --join <HOST_IP:8420> --code <6_DIGIT_CODE>` or use `Launch-Node-Linux.sh`, `Launch-Node-Termux.sh`, or `Launch-Node-Windows.bat`.

Desktop, mobile (iPhone/iPad Safari), and Meta Quest 3/3S headsets connect directly to the primary host's `:8420` PWA thin-client interface over LAN or Tailscale HTTPS (`tailscale serve --bg 8420`).
