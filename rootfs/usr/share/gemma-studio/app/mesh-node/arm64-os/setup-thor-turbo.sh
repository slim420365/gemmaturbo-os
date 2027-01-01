#!/bin/sh
# GemmaTurbo OS v4.3.4 / Gemma Suite v10.9.0 — AYN Thor PC-Class Ultra Turbo Setup (SD-Card Only)
# Target: Qualcomm Snapdragon 8 Gen 2 (SM8550) · Adreno 740 · 1080p@120Hz + 1240x1080@60Hz AMOLED
# Safety: 100% confined to the Linux SD card filesystem. NEVER writes to internal Android storage.
set -eu

NODE_DIR="${GEMMA_NODE_DIR:-$HOME/.local/share/gemma-node}"
CFG_DIR="$HOME/.config/gemma-thor"
CFG_PY="$NODE_DIR/arm64-os/thor-config.py"
CACHE_DIR="$HOME/.cache/gemma-thor-shaders"
APPS_DIR="$HOME/.local/share/applications"

mkdir -p "$CFG_DIR" "$CACHE_DIR" "$APPS_DIR"

# 1. Detect RAM tier & compute optimal zram size (zstd compressed RAM swap, zero SD swap)
RAM_KB="$(awk '/MemTotal:/ {print $2}' /proc/meminfo 2>/dev/null || echo 8388608)"
RAM_GB=$(( (RAM_KB + 524288) / 1048576 ))
if [ "$RAM_GB" -le 8 ]; then
  ZRAM_MB=$(( RAM_KB / 1024 ))
elif [ "$RAM_GB" -le 12 ]; then
  ZRAM_MB=$(( (RAM_KB * 3) / 4096 ))
else
  ZRAM_MB=$(( RAM_KB / 2048 ))
fi

# 2. Write Modern Turnip + DXVK 2.x + Proton + 3-Tier FEX-Emu / Box64 JIT env profile
cat << 'ENVEOF' > "$CFG_DIR/thor-game-env.sh"
#!/bin/sh
# GemmaTurbo OS v4.3.4 — AYN Thor (SM8550 / Adreno 740) PC-Class Gaming Profile
export MESA_SHADER_CACHE_DIR="${MESA_SHADER_CACHE_DIR:-$HOME/.cache/gemma-thor-shaders}"
export MESA_SHADER_CACHE_MAX_SIZE="4G"
export MESA_SHADER_CACHE_DISABLE="false"

# Modern Turnip (Adreno 740) + DXVK 2.x + VKD3D + Proton sync flags
export TU_DEBUG="${TU_DEBUG:-noconform}"
export DXVK_ASYNC="1"
export DXVK_GPLASYNCCACHE="1"
export DXVK_STATE_CACHE="1"
export DXVK_STATE_CACHE_PATH="${DXVK_STATE_CACHE_PATH:-$HOME/.cache/gemma-thor-shaders}"
export VKD3D_CONFIG="no_upload_hvv"
export VKD3D_SHADER_CACHE_PATH="${VKD3D_SHADER_CACHE_PATH:-$HOME/.cache/gemma-thor-shaders}"
export WINEESYNC="1"
export WINEFSYNC="1"
export PROTON_NO_ESYNC="0"
export PROTON_ENABLE_NVAPI="0"
export MESA_VK_WSI_PRESENT_MODE="${THOR_PRESENT_MODE:-mailbox}"

# Optional LD_PRELOAD guard for native ARM64 launchers (avoids x86 gameoverlayrenderer.so warnings)
if [ "${THOR_CLEAN_LD_PRELOAD:-0}" = "1" ]; then
  unset LD_PRELOAD
fi

# 3-Tier FEX-Emu + Box64 JIT Tuning (turbo | half-tso | safe)
TIER="${THOR_FEX_TIER:-turbo}"
[ "${THOR_SAFE_TRANSLATION:-0}" = "1" ] && TIER="safe"

case "$TIER" in
  safe)
    export BOX64_DYNAREC_BIGBLOCK="1"
    export BOX64_DYNAREC_STRONGMEM="1"
    export BOX64_DYNAREC_SAFEFLAGS="2"
    export BOX64_DYNAREC_CALLRET="0"
    export BOX64_UNITYPLAYER="1"
    export BOX64_LOG="0"
    export FEX_TSOENABLED="1"
    export FEX_MULTIBLOCK="0"
    export FEX_SILENTLOG="1"
    ;;
  half-tso)
    export BOX64_DYNAREC_BIGBLOCK="2"
    export BOX64_DYNAREC_STRONGMEM="1"
    export BOX64_DYNAREC_SAFEFLAGS="2"
    export BOX64_DYNAREC_FASTROUND="1"
    export BOX64_DYNAREC_FASTNAN="1"
    export BOX64_DYNAREC_CALLRET="1"
    export BOX64_DYNAREC_FORWARD="256"
    export BOX64_UNITYPLAYER="1"
    export BOX64_LOG="0"
    export FEX_TSOENABLED="1"
    export FEX_HALFBARRIERTSOENABLED="1"
    export FEX_VECTORTSOENABLED="0"
    export FEX_MEMCPYSETTTSOENABLED="0"
    export FEX_MULTIBLOCK="1"
    export FEX_X87REDUCEDPRECISION="1"
    export FEX_SILENTLOG="1"
    export FEX_SMALLTSC="1"
    ;;
  *)
    export BOX64_DYNAREC_BIGBLOCK="3"
    export BOX64_DYNAREC_STRONGMEM="0"
    export BOX64_DYNAREC_SAFEFLAGS="1"
    export BOX64_DYNAREC_FASTROUND="1"
    export BOX64_DYNAREC_FASTNAN="1"
    export BOX64_DYNAREC_CALLRET="1"
    export BOX64_DYNAREC_FORWARD="512"
    export BOX64_UNITYPLAYER="1"
    export BOX64_LOG="0"
    export FEX_TSOENABLED="0"
    export FEX_MULTIBLOCK="1"
    export FEX_X87REDUCEDPRECISION="1"
    export FEX_SILENTLOG="1"
    export FEX_SMALLTSC="1"
    ;;
esac
ENVEOF
chmod +x "$CFG_DIR/thor-game-env.sh"


# 2b. Write GemmaTurbo OS v4.3.4 AI Workload Uplift profile (5 big cores + Adreno 740 Vulkan + RAM-tier + USB-C NCM)
if [ "$RAM_GB" -le 8 ]; then
  AI_KV="q4_0"; AI_CTX="4096"; AI_PAR="1"; AI_MAXM="1"
elif [ "$RAM_GB" -le 12 ]; then
  AI_KV="q8_0"; AI_CTX="8192"; AI_PAR="2"; AI_MAXM="1"
else
  AI_KV="q8_0"; AI_CTX="16384"; AI_PAR="2"; AI_MAXM="2"
fi

cat << AIEOF > "$CFG_DIR/thor-ai-env.sh"
#!/bin/sh
# GemmaTurbo OS v4.3.4 — AYN Thor AI Workload Uplifts (${RAM_GB} GB RAM tier)
# 1. Pin LLM inference strictly to the 5 big cores (4x Gold + 1x Prime X3: cpu3-7)
export THOR_AI_BIG_CORES="3-7"
export OLLAMA_NUM_THREAD="5"
export LLAMA_ARG_THREADS="5"
# 2. Adreno 740 Vulkan Offload + Flash Attention
export OLLAMA_VULKAN="1"
export GGML_VK_VISIBLE_DEVICES="0"
export OLLAMA_FLASH_ATTENTION="1"
# 3. Auto-sized for ${RAM_GB} GB RAM tier (prevents zram thrashing)
export OLLAMA_KV_CACHE_TYPE="${AI_KV}"
export OLLAMA_NUM_CTX="${AI_CTX}"
export OLLAMA_NUM_PARALLEL="${AI_PAR}"
export OLLAMA_MAX_LOADED_MODELS="${AI_MAXM}"
export OLLAMA_KEEP_ALIVE="5m"
# 4. USB-C 5 Gbps NCM Fast-Lane Priority
export GEMMA_FAST_LANE_IFACE="usb0"
export GEMMA_FAST_LANE_IP="10.77.0.2"
AIEOF
chmod +x "$CFG_DIR/thor-ai-env.sh"

# Install user systemd drop-in for Ollama (5-big-core CPUAffinity + Vulkan + RAM-tier env)
mkdir -p "$HOME/.config/systemd/user/ollama.service.d"
cat << OEOF > "$HOME/.config/systemd/user/ollama.service.d/99-gemma-thor-ai.conf"
[Service]
CPUAffinity=3-7
Environment="OLLAMA_NUM_THREAD=5"
Environment="OLLAMA_VULKAN=1"
Environment="GGML_VK_VISIBLE_DEVICES=0"
Environment="OLLAMA_FLASH_ATTENTION=1"
Environment="OLLAMA_KV_CACHE_TYPE=${AI_KV}"
Environment="OLLAMA_NUM_CTX=${AI_CTX}"
Environment="OLLAMA_NUM_PARALLEL=${AI_PAR}"
Environment="OLLAMA_MAX_LOADED_MODELS=${AI_MAXM}"
Environment="OLLAMA_KEEP_ALIVE=5m"
OEOF

# 3. Write OLED-Matched Gamescope Launcher (40/60/120 FPS cadence + CPU 3-7 pin + steamwebhelper pin)
cat << 'GSEOF' > "$CFG_DIR/thor-gamescope-launch.sh"
#!/bin/sh
CFG_DIR="$HOME/.config/gemma-thor"
NODE_DIR="${GEMMA_NODE_DIR:-$HOME/.local/share/gemma-node}"
CFG_PY="$NODE_DIR/arm64-os/thor-config.py"
PRESET="720p"
HZ="120"
FPS_CAP="60"
FEX_MODE="turbo"
PRESENT_MODE="mailbox"
CLEAN_LD_PRELOAD="0"
MANGOHUD_ENABLED="1"

if [ -f "$CFG_PY" ] && command -v python3 >/dev/null 2>&1; then
  eval "$(python3 "$CFG_PY" env "${SteamAppId:-${SteamGameId:-}}" 2>/dev/null || true)"
fi

export THOR_FEX_TIER="$FEX_MODE"
export THOR_PRESENT_MODE="$PRESENT_MODE"
export THOR_CLEAN_LD_PRELOAD="$CLEAN_LD_PRELOAD"
export MANGOHUD="${MANGOHUD:-$MANGOHUD_ENABLED}"

while [ $# -gt 0 ]; do
  case "$1" in
    720p|540p|1080p) PRESET="$1"; shift ;;
    40fps) FPS_CAP="40"; shift ;;
    60fps) FPS_CAP="60"; shift ;;
    120fps) FPS_CAP="120"; shift ;;
    --half-tso) export THOR_FEX_TIER="half-tso"; shift ;;
    --safe) export THOR_FEX_TIER="safe"; shift ;;
    --) shift; break ;;
    *) break ;;
  esac
done

. "$CFG_DIR/thor-game-env.sh"

# Pin Steam Chromium webhelper to efficiency cores (cpu0-2) so games own cpu3-7
if command -v taskset >/dev/null 2>&1; then
  for pid in $(pgrep -f "steamwebhelper" 2>/dev/null || true); do
    taskset -pc 0-2 "$pid" >/dev/null 2>&1 || true
  done
fi

# Exact OLED cadence on 120Hz panel: 40fps (3:1), 60fps (2:1), 120fps (1:1)
LIMIT_FLAG="--framerate-limit $FPS_CAP"
case "$PRESET" in
  540p)  GS_ARGS="-w 960 -h 540 -W 1920 -H 1080 -r $HZ $LIMIT_FLAG -F fsr --fsr-sharpness 4 -f" ;;
  1080p) GS_ARGS="-w 1920 -h 1080 -W 1920 -H 1080 -r $HZ $LIMIT_FLAG -f" ;;
  *)     GS_ARGS="-w 1280 -h 720 -W 1920 -H 1080 -r $HZ $LIMIT_FLAG -F fsr --fsr-sharpness 3 -f" ;;
esac

if command -v gamescope >/dev/null 2>&1; then
  if command -v taskset >/dev/null 2>&1; then
    exec taskset -c 3-7 gamescope $GS_ARGS -- "$@"
  fi
  exec gamescope $GS_ARGS -- "$@"
else
  if command -v taskset >/dev/null 2>&1; then
    exec taskset -c 3-7 "$@"
  fi
  exec "$@"
fi
GSEOF
chmod +x "$CFG_DIR/thor-gamescope-launch.sh"

# 3b. Install zero-command global Steam wrapper shim (~/.local/bin/steam)
mkdir -p "$HOME/.local/bin"
cat << 'STEOF' > "$HOME/.local/bin/steam"
#!/bin/sh
CFG_DIR="$HOME/.config/gemma-thor"
[ -f "$CFG_DIR/thor-game-env.sh" ] && . "$CFG_DIR/thor-game-env.sh"
export MANGOHUD="${MANGOHUD:-1}"
REAL_STEAM=""
for cand in /usr/bin/steam /usr/games/steam /usr/local/bin/steam; do
  [ -x "$cand" ] && REAL_STEAM="$cand" && break
done
if [ -n "$REAL_STEAM" ]; then
  exec "$REAL_STEAM" "$@"
fi
echo "[WARN] Real steam binary not found."
exit 1
STEOF
chmod +x "$HOME/.local/bin/steam"

# 4. Initialize/migrate unified config.json (schema v2) & sync theme
if [ -f "$CFG_PY" ] && command -v python3 >/dev/null 2>&1; then
  python3 "$CFG_PY" migrate >/dev/null 2>&1 || true
fi
if [ -f "$NODE_DIR/arm64-os/thor-sync-theme.py" ]; then
  python3 "$NODE_DIR/arm64-os/thor-sync-theme.py" >/dev/null 2>&1 || true
fi

# 5. Register Native Steam Library Tile ("GemmaTurbo AI Mode") with custom Steam grid art
if [ -f "$NODE_DIR/arm64-os/thor-steam-shortcut.py" ] && command -v python3 >/dev/null 2>&1; then
  python3 "$NODE_DIR/arm64-os/thor-steam-shortcut.py" >/dev/null 2>&1 || true
fi

# 6. Write safe SD-card optimization reference (never modifies internal Android partitions!)
cat << FSTABEOF > "$CFG_DIR/RECOMMENDED_SD_SYSCTL_AND_MOUNT.txt"
# Generated for AYN Thor (${RAM_GB} GB RAM detected) — GemmaTurbo OS v4.3.4 (SD Card Linux ONLY)
# /etc/fstab mount flags for game partition (SD card only): noatime,commit=60
# RAM /tmp: tmpfs /tmp tmpfs defaults,noatime,mode=1777,size=2G 0 0
# zram (zstd): recommended size ${ZRAM_MB} MB, priority 100
# sysctl: vm.swappiness=100, vm.page-cluster=0, vm.dirty_ratio=10, vm.dirty_background_ratio=5, vm.max_map_count=2147483642
# SD I/O: kyber or mq-deadline scheduler, read_ahead_kb=512
FSTABEOF

# 7. Apply root-only SteamOS-grade sysctl + zram + SD I/O + GPU/Fan udev rules + IRQ pin
if [ "$(id -u)" = "0" ]; then
  if [ -w /etc/sysctl.d ]; then
    cat << 'SYSEOF' > /etc/sysctl.d/99-gemma-thor-game.conf
vm.swappiness=100
vm.page-cluster=0
vm.dirty_ratio=10
vm.dirty_background_ratio=5
vm.max_map_count=2147483642
SYSEOF
    sysctl --system >/dev/null 2>&1 || true
  fi
  if [ -e /sys/class/zram-control ] || [ -e /dev/zram0 ]; then
    swapoff -a 2>/dev/null || true
    modprobe zram 2>/dev/null || true
    [ -w /sys/block/zram0/comp_algorithm ] && echo zstd > /sys/block/zram0/comp_algorithm 2>/dev/null || true
    if [ -w /sys/block/zram0/disksize ]; then
      echo "${ZRAM_MB}M" > /sys/block/zram0/disksize 2>/dev/null || true
      mkswap /dev/zram0 >/dev/null 2>&1 || true
      swapon -p 100 /dev/zram0 2>/dev/null || true
    fi
  fi
  # Tune SD card block queues (kyber/mq-deadline + 512 KB read-ahead)
  for q in /sys/block/mmcblk*/queue; do
    [ -d "$q" ] || continue
    if [ -w "$q/scheduler" ]; then
      for sched in kyber mq-deadline none; do
        if grep -qw "$sched" "$q/scheduler" 2>/dev/null; then
          echo "$sched" > "$q/scheduler" 2>/dev/null || true
          break
        fi
      done
    fi
    [ -w "$q/read_ahead_kb" ] && echo 512 > "$q/read_ahead_kb" 2>/dev/null || true
  done
  # Pin Adreno GPU & USB IRQs to efficiency cores (cpu0-2)
  for irq_dir in /proc/irq/[0-9]*; do
    [ -d "$irq_dir" ] || continue
    if ls "$irq_dir" 2>/dev/null | grep -qiE "kgsl|adreno|gpu|dwc3|xhci|mdss|dpu"; then
      [ -w "$irq_dir/smp_affinity_list" ] && echo "0-2" > "$irq_dir/smp_affinity_list" 2>/dev/null || true
    fi
  done
  if [ -w /etc/udev/rules.d ]; then
    cat << 'UDEVEOF' > /etc/udev/rules.d/99-gemma-thor-fan.rules
SUBSYSTEM=="hwmon", ACTION=="add|change", RUN+="/bin/sh -c 'chmod 0666 /sys$devpath/pwm[0-9] /sys$devpath/pwm[0-9]_enable 2>/dev/null || true'"
UDEVEOF
    cat << 'GPUEOF' > /etc/udev/rules.d/99-gemma-thor-gpu.rules
SUBSYSTEM=="devfreq", ACTION=="add|change", RUN+="/bin/sh -c 'chmod 0666 /sys$devpath/governor /sys$devpath/min_freq 2>/dev/null || true'"
ACTION=="add|change", KERNEL=="mmcblk[0-9]", ATTR{queue/read_ahead_kb}="512"
GPUEOF
    udevadm control --reload-rules >/dev/null 2>&1 || true
  fi
  echo "[OK] Applied SteamOS sysctl (vm.max_map_count=2147483642), zstd zram (${ZRAM_MB} MB), SD I/O (512 KB), IRQ pin, and GPU/Fan udev rules."
fi

# 8. Clean duplicate legacy launchers -> install ONE unified console switcher shortcut
rm -f "$APPS_DIR/thor-game-balanced.desktop"       "$APPS_DIR/thor-game-turbo.desktop"       "$APPS_DIR/thor-ai-turbo.desktop"       "$APPS_DIR/gemma-mode-toggle.desktop"

cat << DEOF > "$APPS_DIR/gemma-thor-switch.desktop"
[Desktop Entry]
Name=GemmaTurbo OS: Game / AI Switcher
Comment=Open the Game | AI Boot Picker & mode switcher
Exec=sh -c "$NODE_DIR/arm64-os/gemmaturbo-ctl.sh picker"
Terminal=false
Type=Application
Categories=Game;Utility;
DEOF
chmod +x "$APPS_DIR/gemma-thor-switch.desktop"

# 9. Install login autostart Game | AI boot picker + Gamepad Hotkey Daemon (Select+L1+R1 hold 2s)
AUTOSTART_DIR="$HOME/.config/autostart"
mkdir -p "$AUTOSTART_DIR"
# GemmaTurbo OS v4.3.4: Remove legacy boot-picker autostart so KDE Plasma Desktop Mode NEVER crashes
rm -f "$AUTOSTART_DIR/gemma-thor-boot-picker.desktop"
rm -f "$HOME/.config/autostart/gemma-thor-boot-picker.desktop"

# Auto-download & install Full-Fat Gemma Studio v12.3.4 into ~/.local/share/gemma-studio
STUDIO_DIR="${GEMMA_STUDIO_DIR:-$HOME/.local/share/gemma-studio}"
[ -x "$NODE_DIR/arm64-os/gemmaturbo-ab-update.sh" ] && sh "$NODE_DIR/arm64-os/gemmaturbo-ab-update.sh" snapshot || true
mkdir -p "$STUDIO_DIR" "$HOME/.local/share/applications" "$HOME/Desktop" /tmp/gt_studio_dl
if [ "${GEMMA_SKIP_STUDIO_DL:-0}" != "1" ] && curl -fsSL "https://api.github.com/repos/slim420365/gemma-suite/releases/latest" -o /tmp/gt_studio_dl/release.json 2>/dev/null; then
  STUDIO_ZIP_URL=$(python3 - << 'PYSTUDIO'
import json
try:
    data = json.load(open("/tmp/gt_studio_dl/release.json"))
    for a in data.get("assets", []):
        n = a.get("name", "")
        if n.startswith("gemma-studio-") and n.endswith(".zip"):
            print(a["browser_download_url"])
            break
except Exception:
    pass
PYSTUDIO
)
  if [ -n "$STUDIO_ZIP_URL" ] && curl -fL "$STUDIO_ZIP_URL" -o /tmp/gt_studio_dl/gemma-studio.zip; then
    rm -rf /tmp/gt_studio_dl/unpack && mkdir -p /tmp/gt_studio_dl/unpack
    unzip -qo /tmp/gt_studio_dl/gemma-studio.zip -d /tmp/gt_studio_dl/unpack
    SRC_STUDIO=$(find /tmp/gt_studio_dl/unpack -maxdepth 1 -mindepth 1 -type d | head -n 1)
    if [ -n "$SRC_STUDIO" ]; then
      rm -rf "$STUDIO_DIR/app" "$STUDIO_DIR/mesh-node"
      cp -a "$SRC_STUDIO"/. "$STUDIO_DIR"/
      [ ! -d "$STUDIO_DIR/.venv" ] && python3 -m venv "$STUDIO_DIR/.venv" || true
      if [ -x "$STUDIO_DIR/.venv/bin/pip" ]; then
        "$STUDIO_DIR/.venv/bin/pip" install --upgrade pip >/dev/null 2>&1 || true
        "$STUDIO_DIR/.venv/bin/pip" install -r "$STUDIO_DIR/app/requirements.txt" uvicorn || true
      fi
    fi
  fi
fi
cat > "$HOME/.local/share/applications/gemma-studio.desktop" << 'DESKEOF'
[Desktop Entry]
Type=Application
Name=Gemma Studio 12
Comment=Full-Fat Bare-Metal Gemma AI Workstation & Compute Mesh
Exec=sh -c "$HOME/.local/share/gemma-node/arm64-os/gemmaturbo-ctl.sh workstation"
Terminal=false
Categories=Development;Utility;
DESKEOF
cp "$HOME/.local/share/applications/gemma-studio.desktop" "$HOME/Desktop/Gemma-Studio.desktop" 2>/dev/null || true
chmod +x "$HOME/Desktop/Gemma-Studio.desktop" 2>/dev/null || true

cat << HEOF > "$AUTOSTART_DIR/gemma-thor-gamepad-hotkey.desktop"
[Desktop Entry]
Name=GemmaTurbo Gamepad Hotkey
Comment=Hold Select+L1+R1 for 2s to flip between Game Mode and AI Mode
Exec=sh -c "python3 $NODE_DIR/arm64-os/thor-gamepad-hotkey.py"
Terminal=false
Type=Application
X-GNOME-Autostart-enabled=true
HEOF
chmod +x "$AUTOSTART_DIR/gemma-thor-gamepad-hotkey.desktop"

echo "[OK] GemmaTurbo OS v4.3.4 PC-Class setup complete (${RAM_GB} GB RAM -> ${ZRAM_MB} MB zstd zram)."
echo "     Unified config: $CFG_DIR/config.json (schema v2)"
echo "     Steam Library tile registered (GemmaTurbo AI Mode) + Gamepad hotkey (Select+L1+R1 2s)"
echo "     Android internal storage was NOT touched."

# 11. Run GemmaTurbo OS v4.3.4 Pre-Flight Doctor
sh "$NODE_DIR/arm64-os/gemmaturbo-ctl.sh" doctor || true
