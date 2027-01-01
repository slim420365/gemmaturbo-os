#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
MODE="${1:-offload}"
NAME="${2:-$(scutil --get LocalHostName 2>/dev/null || hostname -s 2>/dev/null || hostname)}"
echo "Starting Gemma Node v9.14.1 ($NAME · mode=$MODE · macOS)..."
# Advertise via Bonjour/mDNS (dns-sd) if available
DNSSD_PID=""
if command -v dns-sd >/dev/null 2>&1; then
  dns-sd -R "$NAME" _gemma-node._tcp local 8790 >/dev/null 2>&1 &
  DNSSD_PID=$!
fi
cleanup() { [ -n "$DNSSD_PID" ] && kill "$DNSSD_PID" 2>/dev/null || true; }
trap cleanup EXIT INT TERM
exec python3 "$DIR/gemma_node_agent.py" --name "$NAME" --mode "$MODE"
