# GemmaTurbo OS v5.2.0 — AYN Thor Native bootc Image
# Layered directly on top of Armada OS (Fedora 44 ARM64, Kernel 7.2.6, Turnip Adreno 740)
FROM ghcr.io/armada-os/armada:beta

LABEL org.opencontainers.image.title="GemmaTurbo OS (AYN Thor)" \
      org.opencontainers.image.version="5.2.0" \
      org.opencontainers.image.description="AYN Thor native bootc OS layer on Armada OS with omnipresent Bottom AI Deck, First-Boot/Upgrade Setup Wizard (custom user + wheel), dual-screen QtWebEngine Gemma Studio, Ollama ARM64/Vulkan, Decky QAM control, RGB AI sync, and Clamshell Accelerator mode." \
      org.opencontainers.image.source="https://github.com/slim420365/gemmaturbo-os"

# 1. Install Ollama ARM64 directly into /usr/bin/ollama
RUN set -euo pipefail; \
    if curl -fsSL "https://ollama.com/download/ollama-linux-arm64.tar.zst" -o /tmp/ollama-arm64.tar.zst; then \
        command -v zstd >/dev/null 2>&1 || dnf install -y zstd; \
        tar --zstd -xf /tmp/ollama-arm64.tar.zst -C /usr; \
        rm -f /tmp/ollama-arm64.tar.zst; \
    else \
        curl -fsSL "https://ollama.com/download/ollama-linux-arm64.tgz" -o /tmp/ollama-arm64.tgz; \
        tar -xzf /tmp/ollama-arm64.tgz -C /usr; \
        rm -f /tmp/ollama-arm64.tgz; \
    fi; \
    chmod 0755 /usr/bin/ollama

# 2. Copy all GemmaTurbo OS native binaries, services, sudoers, themes, movies, Decky plugin, and Gemma Studio v12.5.0
COPY rootfs/ /

# 3. Pre-build Gemma Studio Python virtualenv in /usr/lib/gemma-studio-venv
RUN set -euo pipefail; \
    python3 -m venv /usr/lib/gemma-studio-venv; \
    /usr/lib/gemma-studio-venv/bin/pip install --no-cache-dir --upgrade pip; \
    grep -vi '^pywebview' /usr/share/gemma-studio/app/requirements.txt > /tmp/studio-reqs.txt; \
    /usr/lib/gemma-studio-venv/bin/pip install --no-cache-dir -r /tmp/studio-reqs.txt; \
    rm -f /tmp/studio-reqs.txt

# 4. Bake CSS Loader & Animation Changer into /usr/share/decky-plugins/ via external script
RUN python3 /usr/libexec/gemmaturbo/bake-decky-plugins.py

# 5. Permissions, OS metadata, and systemd service enablement
RUN set -euo pipefail; \
    chmod 0755 /usr/bin/gemmaturbo-studio /usr/bin/gemmaturbo-bottom-deck \
               /usr/bin/gemmaturbo-ctl /usr/bin/gemmaturbo-hw /usr/bin/gemmaturbo-os-update \
               /usr/bin/gemmaturbo-setup-wizard /usr/bin/gemmaturbo-updater-gui \
               /usr/libexec/gemmaturbo/gemmaturbo-user-sync \
               /usr/libexec/gemmaturbo/gemmaturbo-rgb-daemon \
               /usr/libexec/gemmaturbo/gemmaturbo-lid-guard \
               /usr/libexec/gemmaturbo/gemmaturbo-apply-setup \
               /usr/libexec/gemmaturbo/bake-decky-plugins.py; \
    chmod 0440 /etc/sudoers.d/gemmaturbo; \
    mkdir -p /usr/lib/gemmaturbo; \
    printf '%s\n' "5.2.0" > /usr/lib/gemmaturbo/version; \
    systemctl enable gemmaturbo-user-sync.service gemmaturbo-rgb-daemon.service gemmaturbo-lid-guard.service tailscaled.service; \
    systemctl --global enable gemmaturbo-bottom-deck-gamemode.service || true; \
    sed -i 's/^PRETTY_NAME=.*/PRETTY_NAME="GemmaTurbo OS 5.2.0 (AYN Thor \/ Armada)"/' /usr/lib/os-release || true; \
    bootc container lint || true
