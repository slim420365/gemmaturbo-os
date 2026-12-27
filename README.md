# GemmaTurbo OS v2.6.0 (ARM64)

Companion ARM64 Linux compute-node overlay and OS profile for **Gemma Suite v9.7.2**.

## Release Assets
- **OS Profile:** `gemmaturbo-os-v2.6.0-arm64.zip` (13,286 B · `08cc34b3cfd0cbac9704e66b38feb394e24459a078de6ab1780be3efc27bc477`)
- **Node Overlay (v9.7.2 parity):** `gemma-node-overlay-v9.7.2.tar.gz` (13,417 B · `f2fd24b3e50ef75012d74e72167c0ee551a498d803a722f2bffab4c6a9f35fc6`)
- **Build & Multi-Device Guide:** `GemmaTurbo-OS-v2.6.0-Build-and-Multi-Device-Guide.pdf` (OS-neutral, v9.7.2 parity)

## Key Features
- **Direct PC-to-PC Ethernet:** `setup-direct-ethernet.sh` (`10.88.0.0/24`).
- **Thermal, CPU & Fan Guard:** Live `hwmon` fan RPM/PWM, CPU load/MHz, and throttle policy at `GET /api/node/thermals`.
- **Quick Join:** `python3 gemma_node_agent.py --join <HOST_IP:8420> --code <6_DIGIT_CODE>`.
