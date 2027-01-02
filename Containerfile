# GemmaTurbo OS v6.4.5 — 100% Independent Open-Source AYN Thor ARM64 bootc Image
# Built directly on official upstream Fedora ARM64 bootc + mainline SM8550/Adreno 740/WCN7850 open-source stack.
ARG BASE_IMAGE=quay.io/fedora/fedora-bootc:44
ARG THOR_KERNEL_REPO=""
ARG THOR_KERNEL_PKG="kernel-sm8550-thor"
ARG THOR_DTB_URL=""
ARG THOR_KERNEL_SOURCE=ghcr.io/armada-os/armada:beta
FROM ${THOR_KERNEL_SOURCE} AS thor_kernel_fw
RUN mkdir -p /tmp/thor_touch_stage/usr/lib/firmware /tmp/thor_touch_stage/usr/lib/udev/rules.d && \
    for fwdir in goodix novatek focaltech himax ilitek synaptics; do \
        if [ -d "/usr/lib/firmware/${fwdir}" ]; then \
            cp -a "/usr/lib/firmware/${fwdir}" "/tmp/thor_touch_stage/usr/lib/firmware/"; \
        fi; \
    done && \
    for fwf in /usr/lib/firmware/*goodix* /usr/lib/firmware/*novatek* /usr/lib/firmware/*focal* /usr/lib/firmware/*fts* /usr/lib/firmware/*gt9* /usr/lib/firmware/*nt36* /usr/lib/firmware/*hx83* /usr/lib/firmware/*thor*; do \
        [ -e "$fwf" ] && cp -a "$fwf" /tmp/thor_touch_stage/usr/lib/firmware/ || true; \
    done && \
    for ur in /usr/lib/udev/rules.d/*thor* /usr/lib/udev/rules.d/*touch* /usr/lib/udev/rules.d/*ayn* /usr/lib/udev/rules.d/*display*; do \
        [ -f "$ur" ] && cp -a "$ur" /tmp/thor_touch_stage/usr/lib/udev/rules.d/ || true; \
    done
FROM ${BASE_IMAGE}

ARG THOR_KERNEL_REPO=""
ARG THOR_KERNEL_PKG="kernel-sm8550-thor"
ARG THOR_DTB_URL=""

LABEL org.opencontainers.image.title="GemmaTurbo OS (AYN Thor Independent ARM64 Linux)" \
      org.opencontainers.image.version="6.4.5" \
      org.opencontainers.image.description="100% independent open-source AYN Thor ARM64 bootc OS built on upstream Fedora ARM64 with automatic THOR_KERNEL_REPO/DTB hook, Snapdragon 8 Gen 2 / Adreno 740 Turnip tuning, Wi-Fi 7 & BT 5.3 + LDAC/aptX-HD audio, Zero-Trust firewall & 100% Offline Air-Gap Privacy Mode, native ARM64 Chromium + Google Services, frameless Bottom AI Deck, Gemma Studio v12.19.3, and Ollama ARM64/Vulkan." \
      org.opencontainers.image.source="https://github.com/slim420365/gemmaturbo-os"

# 1. Install 100% Open-Source Upstream Fedora ARM64 Stack + Optional Automated AYN Thor SM8550 Kernel/DTB Hook
RUN set -euo pipefail; \
    if [ -n "${THOR_KERNEL_REPO}" ]; then \
        echo "[GemmaTurbo OS] Enabling custom open-source Thor SM8550 kernel repo: ${THOR_KERNEL_REPO}"; \
        if [[ "${THOR_KERNEL_REPO}" == copr:* ]]; then \
            COPR_SLUG="${THOR_KERNEL_REPO#copr:}"; \
            dnf install -y dnf-plugins-core || true; \
            dnf copr enable -y "${COPR_SLUG}" || true; \
        elif [[ "${THOR_KERNEL_REPO}" == https://* ]]; then \
            curl --proto '=https' --tlsv1.2 -fsSL "${THOR_KERNEL_REPO}" -o /etc/yum.repos.d/gemmaturbo-thor-kernel.repo; \
        fi; \
        if [ -n "${THOR_KERNEL_PKG}" ]; then \
            dnf install -y --allowerasing "${THOR_KERNEL_PKG}" || true; \
        fi; \
    fi; \
    if [ -n "${THOR_DTB_URL}" ] && [[ "${THOR_DTB_URL}" == https://* ]]; then \
        echo "[GemmaTurbo OS] Installing open-source qcs8550-ayn-thor.dtb from ${THOR_DTB_URL}"; \
        mkdir -p /boot/dtb/qcom; \
        curl --proto '=https' --tlsv1.2 -fsSL "${THOR_DTB_URL}" -o /boot/dtb/qcom/qcs8550-ayn-thor.dtb; \
        for kdir in /usr/lib/modules/*; do \
        if [ -d "$kdir" ] && [ -f "$kdir/vmlinuz" ]; then \
            kver="$(basename "$kdir")"; \
            MODS=""; \
            for m in ufs_qcom ufshcd-pltfrm ufshcd-core phy-qcom-qmp-ufs sd_mod scsi_mod \
                     pinctrl-sm8550 pinctrl-sm8550-lpass-lpi pinctrl-msm gcc-sm8550 dispcc-sm8550 gpucc-sm8550 tcsrcc-sm8550 \
                     qcom_rpmh rpmh-regulator qcom-rpmh-rsc qcom_rpmhpd qnoc-sm8550 icc-rpmh icc-osm-l3 \
                     cmd-db llcc-qcom spmi-pmic-arb qcom-spmi-pmic regmap-spmi qcom-geni-se i2c-qcom-geni \
                     msm panel-chipone-icna35xx panel-chipwealth-ch13726a drm_display_helper drm_dp_aux_bus \
                     btrfs vfat ext4; do \
                if modinfo -k "$kver" -F filename "$m" 2>/dev/null | grep -q "\.ko"; then \
                    MODS="$MODS $m"; \
                fi; \
            done; \
            echo "Rebuilding QCS8550/AYN Thor initramfs for ${kver} with modules:${MODS}"; \
            dracut --force --no-hostonly --zstd --add-drivers "$MODS" --kver "$kver" "$kdir/initramfs.img"; \
            if modinfo -k "$kver" -F filename ufs_qcom 2>/dev/null | grep -q "\.ko"; then \
                lsinitrd "$kdir/initramfs.img" | grep -q "ufs_qcom" || { echo "FATAL: ufs_qcom missing!"; exit 1; }; \
            fi; \
            lsinitrd "$kdir/initramfs.img" | grep -q "panel-chipone-icna35xx" || { echo "FATAL: Thor OLED panel driver missing!"; exit 1; }; \
        fi; \
    done; \
    fi; \
    dnf install -y --setopt=install_weak_deps=False \
        plasma-desktop sddm kwin-wayland konsole dolphin kio-extras kio-gdrive kaccounts-providers gvfs-mtp \
        xdg-desktop-portal-kde qt6-qtbase qt6-qtwayland qt6-qtvirtualkeyboard python3-pyside6 \
        mesa-vulkan-drivers mesa-dri-drivers vulkan-loader gamescope gamemode mangohud \
        pipewire pipewire-alsa pipewire-pulseaudio wireplumber bluez bluez-tools \
        linux-firmware atheros-firmware qcom-firmware alsa-ucm steam-devices \
        NetworkManager NetworkManager-wifi firewalld nftables power-profiles-daemon zram-generator \
        chromium python3 python3-pip curl jq zstd flatpak polkit sudo \
    || true; \
    dnf install -y --nogpgcheck --repofrompath 'terra,https://repos.fyralabs.com/terra$releasever' terra-release || true; \
    dnf install -y --setopt=install_weak_deps=False terra-gamescope steam-notif-daemon || true; \
    curl --proto '=https' --tlsv1.2 -fsSL https://pkgs.tailscale.com/stable/fedora/tailscale.repo -o /etc/yum.repos.d/tailscale.repo || true; \
    dnf install -y tailscale || true; \
    for unit in NetworkManager-wait-online.service \
                ModemManager.service cups.service cups.socket cups-browsed.service \
                avahi-daemon.service avahi-daemon.socket \
                dnf-makecache.timer dnf5-makecache.timer packagekit.service lvm2-monitor.service \
                bootc-fetch-apply-updates.service bootc-fetch-apply-updates.timer \
                sshd.service; do \
        systemctl mask "$unit" 2>/dev/null || true; \
    done; \
    dnf clean all && rm -rf /var/cache/dnf/*


# 1b. Install GPL QCS8550 AYN Thor Kernel, SM8550/WCN7850 Firmware & ALSA UCM2 (hardware layer only)
RUN rm -rf /usr/lib/modules/*
COPY --from=thor_kernel_fw /usr/lib/modules/ /usr/lib/modules/
COPY --from=thor_kernel_fw /usr/lib/firmware/qcom/ /usr/lib/firmware/qcom/
COPY --from=thor_kernel_fw /usr/lib/firmware/ath12k/ /usr/lib/firmware/ath12k/
COPY --from=thor_kernel_fw /usr/lib/firmware/qca/ /usr/lib/firmware/qca/
COPY --from=thor_kernel_fw /usr/share/alsa/ucm2/ /usr/share/alsa/ucm2/
COPY --from=thor_kernel_fw /tmp/thor_touch_stage/ /rmware/${fwdir}" ]; then \
            mkdir -p "/usr/lib/firmware/${fwdir}"; \
            cp -a "/mnt/thor_lib/firmware/${fwdir}/." "/usr/lib/firmware/${fwdir}/"; \
        fi; \
    done; \
    for fwf in /mnt/thor_lib/firmware/*goodix* /mnt/thor_lib/firmware/*novatek* /mnt/thor_lib/firmware/*focal* /mnt/thor_lib/firmware/*fts* /mnt/thor_lib/firmware/*gt9* /mnt/thor_lib/firmware/*nt36* /mnt/thor_lib/firmware/*hx83* /mnt/thor_lib/firmware/*thor*; do \
        [ -e "$fwf" ] && cp -a "$fwf" /usr/lib/firmware/ || true; \
    done; \
    if [ -d /mnt/thor_lib/udev/rules.d ]; then \
        mkdir -p /usr/lib/udev/rules.d; \
        for ur in /mnt/thor_lib/udev/rules.d/*thor* /mnt/thor_lib/udev/rules.d/*touch* /mnt/thor_lib/udev/rules.d/*ayn* /mnt/thor_lib/udev/rules.d/*display*; do \
            [ -f "$ur" ] && cp -a "$ur" /usr/lib/udev/rules.d/ || true; \
        done; \
    fi

# 2. Install Ollama ARM64 Binary (TLS 1.2+ enforced)
RUN set -euo pipefail; \
    curl --proto '=https' --tlsv1.2 -fsSL https://ollama.com/download/ollama-linux-arm64.tar.zst -o /tmp/ollama.tar.zst && \
    tar --zstd -xf /tmp/ollama.tar.zst -C /usr && \
    rm -f /tmp/ollama.tar.zst

# 3. Copy GemmaTurbo OS Rootfs Overlay
COPY rootfs/ /

# 4. Set OS Branding, Python Venv, Permissions, Bluetooth Hardening & Systemd Presets
RUN set -euo pipefail; \
    printf 'NAME="GemmaTurbo OS"\nVERSION="6.4.5 (AYN Thor Independent ARM64)"\nID=gemmaturbo\nID_LIKE=fedora\nVERSION_ID="6.4.5"\nPRETTY_NAME="GemmaTurbo OS 6.4.5 (AYN Thor)"\nHOME_URL="https://github.com/slim420365/gemmaturbo-os"\n' > /etc/os-release; \
    python3 -m venv /usr/lib/gemma-studio-venv && \
    /usr/lib/gemma-studio-venv/bin/pip install --no-cache-dir --upgrade pip && \
    /usr/lib/gemma-studio-venv/bin/pip install --no-cache-dir -r /usr/share/gemma-studio/app/requirements.txt; \
    if [ -f /boot/dtb/qcom/qcs8550-ayn-thor.dtb ]; then \
        for kdir in /usr/lib/modules/*; do \
            if [ -d "$kdir" ]; then \
                mkdir -p "$kdir/dtb/qcom"; \
                cp -f /boot/dtb/qcom/qcs8550-ayn-thor.dtb "$kdir/dtb/qcom/qcs8550-ayn-thor.dtb"; \
            fi; \
        done; \
    fi; \
    if [ -f /usr/lib/firmware/qcom/sm8550/AYN-Odin2-tplg.bin ] && [ ! -e /usr/lib/firmware/qcom/sm8550/AYN-Thor-tplg.bin ]; then \
        ln -sf AYN-Odin2-tplg.bin /usr/lib/firmware/qcom/sm8550/AYN-Thor-tplg.bin; \
    fi; \
    for kdir in /usr/lib/modules/*; do \
        if [ -d "$kdir" ] && [ -f "$kdir/vmlinuz" ]; then \
            kver="$(basename "$kdir")"; \
            echo "Rebuilding QCS8550/AYN Thor initramfs for ${kver}..."; \
            dracut --force --no-hostonly --zstd --kver "$kver" "$kdir/initramfs.img"; \
            lsinitrd "$kdir/initramfs.img" > /tmp/initrd.list; \
            grep -Fq "ostree-prepare-root" /tmp/initrd.list || { echo "FATAL: ostree-prepare-root missing!"; exit 1; }; \
            rm -f /tmp/initrd.list; \
            test -f "$kdir/dtb/qcom/qcs8550-ayn-thor.dtb" || { echo "FATAL: qcs8550-ayn-thor.dtb missing!"; exit 1; }; \
            find "$kdir" -name "rsinput.ko*" | grep -q . || { echo "FATAL: rsinput.ko missing!"; exit 1; }; \
        fi; \
    done; \
    systemctl set-default graphical.target || true; \
    chmod 0755 /usr/bin/gemmaturbo-* /usr/bin/steamos-update /usr/libexec/gemmaturbo/*; \
    chmod 0440 /etc/sudoers.d/gemmaturbo; \
    if [ -f /etc/bluetooth/main.conf ]; then \
        sed -i -E 's/^#?FastConnectable\s*=.*/FastConnectable = true/; s/^#?JustWorksRepairing\s*=.*/JustWorksRepairing = confirm/; s/^#?MultiProfile\s*=.*/MultiProfile = multiple/; s/^#?AutoEnable\s*=.*/AutoEnable = true/; s/^#?Experimental\s*=.*/Experimental = true/' /etc/bluetooth/main.conf; \
    fi; \
    systemctl mask geoclue.service cups.service abrtd.service abrt-oops.service abrt-xorg.service 2>/dev/null || true; \
    systemctl enable sddm.service NetworkManager.service bluetooth.service power-profiles-daemon.service \
                     firewalld.service tailscaled.service \
                     gemmaturbo-firewall.service gemmaturbo-user-sync.service gemmaturbo-bootimg-sync.service \
                     gemmaturbo-lid-guard.service gemmaturbo-rgb-daemon.service gemmaturbo-inputd.service || true; \
    systemctl --global enable ollama.service gemma-studio.service gemmaturbo-bottom-deck-gamemode.service || true; \
    python3 /usr/libexec/gemmaturbo/bake-decky-plugins.py /usr/share/decky-plugins || true
