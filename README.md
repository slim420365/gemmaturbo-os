# GemmaTurbo OS v2.6.0 (ARM64)

Companion ARM64 Linux compute-node overlay and OS profile for **Gemma Suite v9.7.1**.

## Release Assets
- **OS Profile:** `gemmaturbo-os-v2.6.0-arm64.zip` (13,286 B · `08cc34b3cfd0cbac9704e66b38feb394e24459a078de6ab1780be3efc27bc477`)
- **Node Overlay (v9.7.1 parity):** `gemma-node-overlay-v9.7.1.tar.gz` (13,420 B · `57aac9507d8e371cdc776443da6009d1fb31dca62031b92a43f573987960d9ea`)
- **Build & Multi-Device Guide:** `GemmaTurbo-OS-v2.6.0-Build-and-Multi-Device-Guide.pdf` (OS-neutral)

## What's New in Overlay v9.7.1
- **Direct PC-to-PC Ethernet:** `setup-direct-ethernet.sh` (`10.88.0.0/24` point-to-point helper).
- **Thermal, CPU & Fan Guard:** Live `hwmon` fan RPM/PWM, CPU load/MHz, and overheat/throttle policy at `GET /api/node/thermals`.
- **Quick Join:** `python3 gemma_node_agent.py --join <HOST_IP:8420> --code <6_DIGIT_CODE>`.
