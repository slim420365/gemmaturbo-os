#!/bin/sh
# GemmaTurbo OS v4.3.4 / Gemma Suite v10.9.0 — AYN Thor Game Mode <-> AI Turbo Mode Switcher (POSIX)
# Target: AYN Thor (Snapdragon 8 Gen 2 / SM8550, Adreno 740) on GemmaTurbo OS Independent ARM64 Linux
# Safety: 100% SD-card isolated. NEVER writes to internal Android storage.
#
# Usage:
#   gemma-node-mode-switch.sh game         # Battery Balanced Game Mode (0 AI daemons, schedutil + adaptive GPU)
#   gemma-node-mode-switch.sh turbo        # Ultra Turbo PC-Class Game Mode (0 AI daemons, CPU+Adreno performance + clock floor)
#   gemma-node-mode-switch.sh ai           # AI Turbo Mode (Ollama + Node Agent, Flash Attention, Q8_0 KV)
#   gemma-node-mode-switch.sh ai-kiosk     # Steam Library Tile target: switch to AI Mode + open full-screen AI Kiosk
#   gemma-node-mode-switch.sh steam-return # Flush AI RAM/VRAM cleanly and bring Steam Big Picture back
#   gemma-node-mode-switch.sh toggle       # One-tap flip between Game Mode and AI Turbo Mode
#   gemma-node-mode-switch.sh status       # Show active mode, AI daemons, CPU/GPU governor, RAM & map count

ACTION="${1:-status}"
NODE_DIR="${GEMMA_NODE_DIR:-$HOME/.local/share/gemma-node}"
NODE_AGENT="$NODE_DIR/gemma_node_agent.py"
NODE_LOG="/tmp/gemma-node-handheld.log"
NODE_PID="/tmp/gemma-node-handheld.pid"
NODE_PORT="${GEMMA_NODE_PORT:-8421}"
STUDIO_URL="${GEMMA_STUDIO_URL:-http://127.0.0.1:8420}"

is_ai_running() {
  pgrep -f "gemma_node_agent.py" >/dev/null 2>&1 && return 0
  pgrep -x "ollama" >/dev/null 2>&1 && return 0
  pgrep -x "llama-server" >/dev/null 2>&1 && return 0
  pgrep -x "rpc-server" >/dev/null 2>&1 && return 0
  return 1
}

unload_vram() {
  curl -fsS -m 3 -X POST "$STUDIO_URL/api/egpu/safe-undock" >/dev/null 2>&1 || true
  if command -v ollama >/dev/null 2>&1; then
    for m in $(ollama ps 2>/dev/null | awk 'NR>1 {print $1}'); do
      ollama stop "$m" >/dev/null 2>&1 || true
    done
  fi
}

set_cpu_governor() {
  gov="$1"
  for f in /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor; do
    [ -w "$f" ] && echo "$gov" > "$f" 2>/dev/null || true
  done
}

find_gpu_devfreq_dir() {
  for d in /sys/class/kgsl/kgsl-3d0/devfreq /sys/class/devfreq/*gpu* /sys/class/devfreq/*kgsl* /sys/class/devfreq/*adreno*; do
    if [ -d "$d" ] && [ -r "$d/governor" ]; then
      echo "$d"
      return 0
    fi
  done
  return 1
}

set_gpu_profile() {
  mode="$1"
  gdir="$(find_gpu_devfreq_dir || true)"
  [ -n "$gdir" ] || return 0
  case "$mode" in
    turbo|ai)
      if [ -w "$gdir/governor" ]; then
        echo "performance" > "$gdir/governor" 2>/dev/null || true
      fi
      # Raise GPU min_freq to ~75% of max_freq to eliminate clock-dip micro-stutter
      if [ -r "$gdir/max_freq" ] && [ -w "$gdir/min_freq" ]; then
        maxf="$(cat "$gdir/max_freq" 2>/dev/null || echo 0)"
        if [ "$maxf" -gt 0 ] 2>/dev/null; then
          floor=$(( (maxf * 75) / 100 ))
          echo "$floor" > "$gdir/min_freq" 2>/dev/null || true
        fi
      fi
      ;;
    *)
      if [ -w "$gdir/governor" ]; then
        for cand in msm-adreno-tz simple_ondemand; do
          if grep -qw "$cand" "$gdir/available_governors" 2>/dev/null; then
            echo "$cand" > "$gdir/governor" 2>/dev/null || true
            break
          fi
        done
      fi
      if [ -r "$gdir/available_frequencies" ] && [ -w "$gdir/min_freq" ]; then
        lowf="$(tr ' ' '\n' < "$gdir/available_frequencies" | awk '/^[0-9]+$/' | sort -n | head -n 1)"
        [ -n "$lowf" ] && echo "$lowf" > "$gdir/min_freq" 2>/dev/null || true
      fi
      ;;
  esac
}

pin_steam_bg_and_irqs() {
  if command -v taskset >/dev/null 2>&1; then
    for pid in $(pgrep -f "steamwebhelper" 2>/dev/null || true); do
      taskset -pc 0-2 "$pid" >/dev/null 2>&1 || true
    done
  fi
  if [ "$(id -u)" = "0" ]; then
    for irq_dir in /proc/irq/[0-9]*; do
      [ -d "$irq_dir" ] || continue
      if ls "$irq_dir" 2>/dev/null | grep -qiE "kgsl|adreno|gpu|dwc3|xhci|mdss|dpu"; then
        [ -w "$irq_dir/smp_affinity_list" ] && echo "0-2" > "$irq_dir/smp_affinity_list" 2>/dev/null || true
      fi
    done
  fi
}

apply_sd_io_tuning() {
  [ "$(id -u)" = "0" ] || return 0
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
}

apply_game_sysctl() {
  [ "$(id -u)" = "0" ] || return 0
  sysctl -w vm.swappiness=100 vm.page-cluster=0 vm.dirty_ratio=10 vm.dirty_background_ratio=5 vm.max_map_count=2147483642 >/dev/null 2>&1 || true
}

apply_ai_sysctl() {
  [ "$(id -u)" = "0" ] || return 0
  sysctl -w vm.swappiness=20 vm.page-cluster=0 vm.dirty_ratio=20 vm.dirty_background_ratio=10 vm.max_map_count=2147483642 >/dev/null 2>&1 || true
}

stop_ai_and_trim() {
  unload_vram
  if command -v systemctl >/dev/null 2>&1; then
    systemctl --user stop gemma-node-auto-update.timer 2>/dev/null || true
    systemctl --user stop gemma-node ollama 2>/dev/null || true
    systemctl --user stop tracker-miner-fs-3.service 2>/dev/null || true
    if [ "$(id -u)" = "0" ]; then
      systemctl stop gemma-node ollama llama-server rpc-server cups 2>/dev/null || true
    fi
  fi
  if command -v rc-service >/dev/null 2>&1; then
    rc-service gemma-node stop 2>/dev/null || true
    rc-service ollama stop 2>/dev/null || true
  fi
  if [ -f "$NODE_PID" ]; then
    kill "$(cat "$NODE_PID")" 2>/dev/null || true
    rm -f "$NODE_PID"
  fi
  pkill -f "gemma_node_agent.py" 2>/dev/null || true
  pkill -x "llama-server" 2>/dev/null || true
  pkill -x "rpc-server" 2>/dev/null || true
  pkill -x "ollama" 2>/dev/null || true
  rm -f "$NODE_PID"
  if [ "$(id -u)" = "0" ] && [ -w /proc/sys/vm/drop_caches ]; then
    sync
    echo 3 > /proc/sys/vm/drop_caches 2>/dev/null || true
  fi
}

start_game_balanced() {
  echo "[Thor] Switching to Game Mode (Balanced / Battery)..."
  stop_ai_and_trim
  set_cpu_governor "schedutil"
  set_gpu_profile "balanced"
  apply_game_sysctl
  apply_sd_io_tuning
  pin_steam_bg_and_irqs
  [ -f "$NODE_DIR/arm64-os/thor-fan-control.py" ] && python3 "$NODE_DIR/arm64-os/thor-fan-control.py" apply >/dev/null 2>&1 || true
  sleep 0.4
  if is_ai_running; then
    echo "[WARN] One or more AI processes are still running (may require sudo)."
  else
    echo "[OK] Game Mode (Balanced) ready — 0 AI background services, schedutil + adaptive Adreno 740."
  fi
}

start_game_turbo() {
  echo "[Thor] Switching to Game Mode (PC-CLASS ULTRA TURBO)..."
  stop_ai_and_trim
  set_cpu_governor "performance"
  set_gpu_profile "turbo"
  apply_game_sysctl
  apply_sd_io_tuning
  pin_steam_bg_and_irqs
  [ -f "$HOME/.config/gemma-thor/thor-game-env.sh" ] && . "$HOME/.config/gemma-thor/thor-game-env.sh"
  sleep 0.4
  if is_ai_running; then
    echo "[WARN] One or more AI processes are still running (may require sudo)."
  else
    echo "[OK] Game Mode (ULTRA TURBO) ready — 0 AI daemons, CPU+Adreno 740 performance, Turnip/DXVK 2.x/FEX tuned."
  fi
}

start_ai_mode() {
  echo "[Thor] Switching to AI Turbo Mode (v4.3.4: 5-Big-Core Pin + Adreno Vulkan + USB-C 5Gbps + AI Pre-Ramp)..."
  set_cpu_governor "performance"
  set_gpu_profile "ai"
  apply_ai_sysctl

  # 1. Source auto-sized RAM-tier & Adreno 740 Vulkan env (fallback if setup-thor-turbo not run yet)
  if [ -f "$HOME/.config/gemma-thor/thor-ai-env.sh" ]; then
    . "$HOME/.config/gemma-thor/thor-ai-env.sh"
  else
    RAM_KB="$(awk '/MemTotal:/ {print $2}' /proc/meminfo 2>/dev/null || echo 8388608)"
    RAM_GB=$(( (RAM_KB + 524288) / 1048576 ))
    export THOR_AI_BIG_CORES="3-7"
    export OLLAMA_NUM_THREAD="5"
    export LLAMA_ARG_THREADS="5"
    export OLLAMA_VULKAN="1"
    export GGML_VK_VISIBLE_DEVICES="0"
    export OLLAMA_FLASH_ATTENTION="1"
    export OLLAMA_KEEP_ALIVE="5m"
    if [ "$RAM_GB" -le 8 ]; then
      export OLLAMA_KV_CACHE_TYPE="q4_0" OLLAMA_NUM_CTX="4096" OLLAMA_NUM_PARALLEL="1" OLLAMA_MAX_LOADED_MODELS="1"
    elif [ "$RAM_GB" -le 12 ]; then
      export OLLAMA_KV_CACHE_TYPE="q8_0" OLLAMA_NUM_CTX="8192" OLLAMA_NUM_PARALLEL="2" OLLAMA_MAX_LOADED_MODELS="1"
    else
      export OLLAMA_KV_CACHE_TYPE="q8_0" OLLAMA_NUM_CTX="16384" OLLAMA_NUM_PARALLEL="2" OLLAMA_MAX_LOADED_MODELS="2"
    fi
  fi

  # 2. Active Cooling Pre-Ramp in AI Mode (50C->45%, 60C->70%, 72C->90%, 80C->100%) without overwriting gaming fan pref
  if [ -f "$NODE_DIR/arm64-os/thor-fan-control.py" ]; then
    python3 "$NODE_DIR/arm64-os/thor-fan-control.py" ai_cool --no-persist >/dev/null 2>&1 || true
  fi

  # 3. USB-C 5 Gbps NCM Fast-Lane Priority (10.77.0.2 over usb0)
  FAST_IP=""
  if [ -x "$NODE_DIR/arm64-os/setup-usb-gadget-ncm.sh" ] && [ "$(id -u)" = "0" ]; then
    bash "$NODE_DIR/arm64-os/setup-usb-gadget-ncm.sh" >/dev/null 2>&1 || true
  fi
  if ip -4 addr show dev usb0 2>/dev/null | grep -q "10\.77\.0\.2"; then
    FAST_IP="10.77.0.2"
    export GEMMA_FAST_LANE_IFACE="usb0"
    export GEMMA_FAST_LANE_IP="10.77.0.2"
    export GEMMA_PREFERRED_BIND="10.77.0.2"
    if [ "$(id -u)" = "0" ]; then
      ip route replace 10.77.0.0/24 dev usb0 metric 10 2>/dev/null || true
    fi
  fi

  if command -v systemctl >/dev/null 2>&1; then
    systemctl --user start ollama gemma-node gemma-node-auto-update.timer 2>/dev/null || true
    if [ "$(id -u)" = "0" ]; then
      systemctl start ollama gemma-node 2>/dev/null || true
    fi
  elif command -v rc-service >/dev/null 2>&1; then
    rc-service ollama start 2>/dev/null || true
    rc-service gemma-node start 2>/dev/null || true
  fi

  # 4. Pin Ollama / llama-server & Node Agent strictly to the 5 big cores (cpu3-7)
  if [ -f "$NODE_AGENT" ] && ! pgrep -f "gemma_node_agent.py" >/dev/null 2>&1; then
    if command -v taskset >/dev/null 2>&1; then
      GEMMA_NODE_PORT="$NODE_PORT"       GEMMA_FAST_LANE_IP="$FAST_IP"       GEMMA_REQUIRE_CHARGING_FOR_WORKER="${GEMMA_REQUIRE_CHARGING_FOR_WORKER:-1}"         nohup taskset -c 3-7 python3 "$NODE_AGENT" >"$NODE_LOG" 2>&1 </dev/null &
    else
      GEMMA_NODE_PORT="$NODE_PORT"       GEMMA_FAST_LANE_IP="$FAST_IP"       GEMMA_REQUIRE_CHARGING_FOR_WORKER="${GEMMA_REQUIRE_CHARGING_FOR_WORKER:-1}"         nohup python3 "$NODE_AGENT" >"$NODE_LOG" 2>&1 </dev/null &
    fi
    echo $! > "$NODE_PID"
    sleep 1
  fi
  if command -v taskset >/dev/null 2>&1; then
    for proc in ollama llama-server rpc-server; do
      for pid in $(pgrep -x "$proc" 2>/dev/null || true); do
        taskset -pc 3-7 "$pid" >/dev/null 2>&1 || true
      done
    done
  fi

  if command -v curl >/dev/null 2>&1 && curl -fsS -m 2 "http://127.0.0.1:$NODE_PORT/health" >/dev/null 2>&1; then
    echo "[OK] AI Turbo Mode v4.3.4 ready — cpu3-7 (-t 5), Vulkan GPU, KV=${OLLAMA_KV_CACHE_TYPE}, USB-C=${FAST_IP:-wifi}, node :$NODE_PORT"
  else
    echo "[OK] AI Turbo Mode v4.3.4 started (port $NODE_PORT initializing; log: $NODE_LOG)"
  fi
}

start_ai_kiosk() {
  start_ai_mode
  for br in chromium chromium-browser google-chrome firefox; do
    if command -v "$br" >/dev/null 2>&1 && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
      if [ "$br" = "firefox" ]; then
        nohup "$br" --kiosk "http://127.0.0.1:$NODE_PORT" >/dev/null 2>&1 </dev/null &
      else
        nohup "$br" --kiosk --no-first-run --disable-infobars --app="http://127.0.0.1:$NODE_PORT" >/dev/null 2>&1 </dev/null &
      fi
      break
    fi
  done
}

return_to_steam() {
  start_game_balanced
  if command -v steam >/dev/null 2>&1; then
    nohup steam -gamepadui >/dev/null 2>&1 </dev/null &
  fi
}

show_status() {
  if is_ai_running; then
    echo "Active Mode: AI Turbo Mode"
  else
    echo "Active Mode: Game Mode (clean — 0 AI background services)"
  fi
  for proc in gemma_node_agent.py ollama llama-server rpc-server; do
    if pgrep -f "$proc" >/dev/null 2>&1; then
      echo "  [ON]  $proc"
    else
      echo "  [OFF] $proc"
    fi
  done
  if [ -r /sys/devices/system/cpu/cpu7/cpufreq/scaling_governor ]; then
    echo "  Prime CPU7 governor: $(cat /sys/devices/system/cpu/cpu7/cpufreq/scaling_governor)"
  elif [ -r /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor ]; then
    echo "  CPU0 governor: $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor)"
  fi
  gdir="$(find_gpu_devfreq_dir || true)"
  if [ -n "$gdir" ]; then
    echo "  Adreno GPU governor: $(cat "$gdir/governor" 2>/dev/null || echo unknown)"
  fi
  if [ -r /proc/sys/vm/max_map_count ]; then
    echo "  vm.max_map_count: $(cat /proc/sys/vm/max_map_count)"
  fi
  if command -v free >/dev/null 2>&1; then
    free -h | awk 'NR<=3 {print "  " $0}'
  fi
  echo "Switch: gemma-node-mode-switch.sh {game|turbo|ai|ai-kiosk|steam-return|toggle|status}"
}

case "$ACTION" in
  game|gaming|balanced) start_game_balanced ;;
  turbo|ultra) start_game_turbo ;;
  ai|node) start_ai_mode ;;
  ai-kiosk) exec "$NODE_DIR/arm64-os/gemmaturbo-ctl.sh" picker ;;
  steam-return) return_to_steam ;;
  toggle)
    if is_ai_running; then start_game_balanced; else start_ai_mode; fi
    ;;
  status) show_status ;;
  *)
    echo "Usage: gemma-node-mode-switch.sh {game|turbo|ai|ai-kiosk|steam-return|toggle|status}"
    exit 1
    ;;
esac
