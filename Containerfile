# GemmaTurbo OS v5.0.1 — AYN Thor Native bootc Image
FROM ghcr.io/armada-os/armada:beta

LABEL org.opencontainers.image.title="GemmaTurbo OS (AYN Thor)" \
      org.opencontainers.image.version="5.0.1" \
      org.opencontainers.image.description="AYN Thor native bootc OS layer on Armada OS with dual-screen QtWebEngine Gemma Studio, Ollama ARM64/Vulkan, Decky QAM control, RGB AI sync, and Clamshell Accelerator mode." \
      org.opencontainers.image.source="https://github.com/slim420365/gemmaturbo-os"

# 1. Install Ollama ARM64 directly into /usr/bin/ollama (.tgz or .tar.zst fallback)
RUN set -euo pipefail; \
    if curl -fsSL "https://ollama.com/download/ollama-linux-arm64.tgz" -o /tmp/ollama.tgz; then \
      tar -xzf /tmp/ollama.tgz -C /usr; rm -f /tmp/ollama.tgz; \
    else \
      curl -fsSL "https://ollama.com/download/ollama-linux-arm64.tar.zst" -o /tmp/ollama.tar.zst; \
      tar --zstd -xf /tmp/ollama.tar.zst -C /usr; rm -f /tmp/ollama.tar.zst; \
    fi; \
    chmod 0755 /usr/bin/ollama

# 2. Copy all GemmaTurbo OS native binaries, services, themes, movies, Decky plugin, and Gemma Studio app
COPY rootfs/ /

# 3. Pre-build Gemma Studio Python virtualenv in /usr/lib/gemma-studio-venv
RUN set -euo pipefail; \
    if ! python3 -m venv /usr/lib/gemma-studio-venv; then \
      dnf -y install python3-pip && dnf clean all; \
      python3 -m venv /usr/lib/gemma-studio-venv; \
    fi; \
    /usr/lib/gemma-studio-venv/bin/pip install --no-cache-dir --upgrade pip; \
    grep -vi '^pywebview' /usr/share/gemma-studio/app/requirements.txt > /tmp/studio-reqs.txt; \
    /usr/lib/gemma-studio-venv/bin/pip install --no-cache-dir -r /tmp/studio-reqs.txt; \
    rm -f /tmp/studio-reqs.txt

# 4. Bake CSS Loader & Animation Changer into /usr/share/decky-plugins/
RUN python3 /usr/libexec/gemmaturbo/bake-decky-plugins.py

# 5. Permissions, OS metadata, and systemd service enablement
RUN set -euo pipefail; \
    chmod 0440 /etc/sudoers.d/gemmaturbo; chmod 0755 /usr/bin/gemmaturbo-studio /usr/bin/gemmaturbo-bottom-deck \
               /usr/bin/gemmaturbo-ctl /usr/bin/gemmaturbo-hw /usr/bin/gemmaturbo-os-update \
               /usr/libexec/gemmaturbo/gemmaturbo-user-sync \
               /usr/libexec/gemmaturbo/gemmaturbo-rgb-daemon \
               /usr/libexec/gemmaturbo/gemmaturbo-lid-guard \
               /usr/libexec/gemmaturbo/bake-decky-plugins.py; \
    mkdir -p /usr/lib/gemmaturbo; \
    printf '%s\n' "5.0.1" > /usr/lib/gemmaturbo/version; \
    systemctl enable gemmaturbo-user-sync.service gemmaturbo-rgb-daemon.service gemmaturbo-lid-guard.service tailscaled.service; \
    sed -i 's/^PRETTY_NAME=.*/PRETTY_NAME="GemmaTurbo OS 5.0.1 (AYN Thor \/ Armada)"/' /usr/lib/os-release || true; \
    bootc container lint || true
