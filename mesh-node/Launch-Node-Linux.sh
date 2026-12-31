#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
MODE="${1:-offload}"
NAME="${2:-$(hostname)}"
echo "Starting Gemma Node v10.3.0 ($NAME · mode=$MODE)..."
# Advertise via Avahi/mDNS if available
AVAHI_PID=""
if command -v avahi-publish >/dev/null 2>&1; then
  avahi-publish -s "$NAME" _gemma-node._tcp 8790 >/dev/null 2>&1 &
  AVAHI_PID=$!
fi
cleanup() { [ -n "$AVAHI_PID" ] && kill "$AVAHI_PID" 2>/dev/null || true; }
trap cleanup EXIT INT TERM
python3 "$DIR/gemma_node_agent.py" --name "$NAME" --mode "$MODE"
