# GemmaTurbo OS v2.7.0 (ARM64)

Companion ARM64 Linux compute-node overlay and OS profile for **Gemma Suite v9.8.0**.

## Release Assets
- **OS Profile:** `gemmaturbo-os-v2.7.0-arm64.zip` (13,286 B · `08cc34b3cfd0cbac9704e66b38feb394e24459a078de6ab1780be3efc27bc477`)
- **Node Overlay (v9.8.0 parity):** `gemma-node-overlay-v9.8.0.tar.gz` (14,108 B · `fd43c4607a1561f76470469f0b43528a790882c9d081d958ff2d40fad77e75f0`)
- **Build & Multi-Device Guide:** `GemmaTurbo-OS-v2.7.0-Build-and-Multi-Device-Guide.pdf` (OS-neutral, v9.8.0 parity)

## Quick Start
- **E-Waste Headless Bootstrap:** `bash setup-ewaste-node.sh <HOST_IP:8420> <6_DIGIT_CODE>`
- **Direct PC-to-PC Ethernet:** `setup-direct-ethernet.sh` (`10.88.0.0/24`)
- **Thermal, CPU & Fan Guard:** Live `hwmon` fan RPM/PWM, CPU load/MHz, and throttle policy at `GET /api/node/thermals`.
