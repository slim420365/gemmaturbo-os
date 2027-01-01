# GemmaTurbo OS v5.1.0 (AYN Thor Native `bootc` Edition)

Native ARM64 `bootc` OS image layered directly on top of Armada OS (`ghcr.io/armada-os/armada:beta`) and synced with **Gemma Suite v12.5.0**.

## What's New in v5.1.0
- **Omnipresent Bottom AI Deck (`DSI-1`)**: Auto-starts at boot and stays always-on in both Steam Game Mode (`armada-run-bottom`) and Plasma Desktop Mode whether or not Gemma Studio is running.
- **Working Live Hardware Controls**: Atomic Adreno 740 Vulkan toggle (`OLLAMA_VULKAN=1/0`), passwordless `armada-power` Eco/Balanced/Performance switching via `/etc/sudoers.d/gemmaturbo`, Workstation/Accelerator/Gaming modes, RGB AI Sync, and Launch Studio.
- **First-Boot & Upgrade Setup Wizard**: Automatically launches on fresh installs and upgrades (e.g. `v5.0.x -> v5.1.0`), acknowledging already-completed steps while configuring custom Linux username, password, full `wheel` (sudo/root) privileges, Tailscale Mesh pairing, starter Gemma model download, and Decky/themes verification.
- **Fixed ARM64 `bootc` Build Pipeline**: Externalized Decky plugin baker (`bake-decky-plugins.py`), dynamic UID-1000 user sync, and automatic cleanup of stale legacy user systemd units.

## Upgrade on AYN Thor
```bash
sudo bootc upgrade --apply
```
