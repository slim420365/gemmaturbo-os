# GemmaTurbo OS v5.0.0 — AYN Thor Native bootc Image
# Layered directly on top of Armada OS (Fedora 44 ARM64, Kernel 7.2.6, Turnip Adreno 740)
FROM ghcr.io/armada-os/armada:beta

LABEL org.opencontainers.image.title="GemmaTurbo OS (AYN Thor)" \
      org.opencontainers.image.version="5.0.0" \
      org.opencontainers.image.description="AYN Thor native bootc OS layer on Armada OS with dual-screen QtWebEngine Gemma Studio, Ollama ARM64/Vulkan, Decky QAM control, RGB AI sync, and Clamshell Accelerator mode." \
      org.opencontainers.image.source="https://github.com/slim420365/gemmaturbo-os"

# 1. Install Ollama ARM64 directly into /usr/bin/ollama (no runtime downloads on Thor)
RUN set -euo pipefail; \
    curl -fsSL "https://ollama.com/download/ollama-linux-arm64.tgz" -o /tmp/ollama-arm64.tgz; \
    tar -xzf /tmp/ollama-arm64.tgz -C /usr; \
    rm -f /tmp/ollama-arm64.tgz; \
    chmod 0755 /usr/bin/ollama

# 2. Copy all GemmaTurbo OS native binaries, services, themes, movies, Decky plugin, and Gemma Studio app
COPY rootfs/ /

# 3. Pre-build Gemma Studio Python virtualenv in /usr/lib/gemma-studio-venv
#    (pywebview is excluded because Armada OS already provides native PySide6 QtWebEngine!)
RUN set -euo pipefail; \
    python3 -m venv /usr/lib/gemma-studio-venv; \
    /usr/lib/gemma-studio-venv/bin/pip install --no-cache-dir --upgrade pip; \
    grep -vi '^pywebview' /usr/share/gemma-studio/app/requirements.txt > /tmp/studio-reqs.txt; \
    /usr/lib/gemma-studio-venv/bin/pip install --no-cache-dir -r /tmp/studio-reqs.txt; \
    rm -f /tmp/studio-reqs.txt

# 4. Bake CSS Loader & Animation Changer into /usr/share/decky-plugins/
#    Armada's native armada-decky-sync.service automatically seeds them into ~/homebrew/plugins on boot!
RUN set -euo pipefail; \
    python3 - << 'PYEOF'
import json, urllib.request, zipfile, io
from pathlib import Path

dest_root = Path("/usr/share/decky-plugins")
dest_root.mkdir(parents=True, exist_ok=True)
req = urllib.request.Request("https://plugins.deckbrew.xyz/plugins", headers={"User-Agent": "GemmaTurbo-OS-Builder/5.0.0"})
plugins = json.loads(urllib.request.urlopen(req, timeout=30).read().decode())

for target_name in ("CSS Loader", "Animation Changer"):
    match = next((p for p in plugins if p.get("name") == target_name), None)
    if not match or not match.get("versions"):
        raise RuntimeError(f"Decky Store plugin not found: {target_name}")
    h = match["versions"][0]["hash"]
    ver = match["versions"][0].get("name", "latest")
    url = f"https://cdn.tzatzikiweeb.moe/file/steam-deck-homebrew/versions/{h}.zip"
    print(f"[DECKY] Baking {target_name} ({ver}) from {url}")
    zreq = urllib.request.Request(url, headers={"User-Agent": "GemmaTurbo-OS-Builder/5.0.0"})
    data = urllib.request.urlopen(zreq, timeout=60).read()
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        zf.extractall(dest_root)
PYEOF

# 5. Permissions, OS metadata, and systemd service enablement
RUN set -euo pipefail; \
    chmod 0755 /usr/bin/gemmaturbo-studio /usr/bin/gemmaturbo-bottom-deck \
               /usr/bin/gemmaturbo-ctl /usr/bin/gemmaturbo-hw /usr/bin/gemmaturbo-os-update \
               /usr/libexec/gemmaturbo/gemmaturbo-user-sync \
               /usr/libexec/gemmaturbo/gemmaturbo-rgb-daemon \
               /usr/libexec/gemmaturbo/gemmaturbo-lid-guard; \
    mkdir -p /usr/lib/gemmaturbo; \
    printf '%s\n' "5.0.0" > /usr/lib/gemmaturbo/version; \
    systemctl enable gemmaturbo-user-sync.service gemmaturbo-rgb-daemon.service gemmaturbo-lid-guard.service tailscaled.service; \
    sed -i 's/^PRETTY_NAME=.*/PRETTY_NAME="GemmaTurbo OS 5.0.0 (AYN Thor \/ Armada)"/' /usr/lib/os-release || true; \
    bootc container lint || true
