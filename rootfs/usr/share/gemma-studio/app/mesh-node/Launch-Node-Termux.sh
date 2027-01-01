#!/usr/bin/env bash
# Quick-Test Launcher for Android devices inside Termux
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
MODE="${1:-offload}"
NAME="${2:-Android-Node}"
echo "[Gemma Node Termux] Checking python3 & llama.cpp..."
command -v python3 >/dev/null 2>&1 || pkg install -y python
if ! command -v llama-server >/dev/null 2>&1 && ! command -v rpc-server >/dev/null 2>&1; then
  echo "Tip: Install llama.cpp in Termux with:"
  echo "  pkg install -y git cmake clang vulkan-headers vulkan-loader-android"
  echo "  git clone https://github.com/ggml-org/llama.cpp && cd llama.cpp"
  echo "  cmake -B build -DGGML_RPC=ON && cmake --build build --target llama-server rpc-server -j\$(nproc)"
fi
termux-wake-lock 2>/dev/null || true
trap 'termux-wake-unlock 2>/dev/null || true' EXIT INT TERM
python3 "$DIR/gemma_node_agent.py" --name "$NAME" --mode "$MODE"
