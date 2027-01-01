#!/usr/bin/env bash
# Gemma Suite v10.3.0 — Direct PC-to-PC Ethernet Link Helper (10.88.0.0/24)
# Usage:
#   sudo bash setup-direct-ethernet.sh host <IFACE> [10.88.0.1/24]
#   sudo bash setup-direct-ethernet.sh node <IFACE> [10.88.0.2/24]
#
# Mirrors USB-NCM (10.77.0.x) for direct Ethernet cables between two machines.
# For 3+ wired nodes, use a Gigabit Ethernet switch instead of daisy-chaining.

ROLE="${1:-}"
IFACE="${2:-}"
CIDR="${3:-}"

if [ -z "$ROLE" ] || [ -z "$IFACE" ]; then
  echo "Usage: sudo bash $0 <host|node> <interface> [cidr]"
  exit 1
fi

if [ -z "$CIDR" ]; then
  if [ "$ROLE" = "host" ]; then
    CIDR="10.88.0.1/24"
  else
    CIDR="10.88.0.2/24"
  fi
fi

if [ ! -d "/sys/class/net/$IFACE" ]; then
  echo "[ERR] Interface '$IFACE' not found under /sys/class/net/"
  exit 1
fi

echo "[info] Configuring $ROLE direct Ethernet link on $IFACE -> $CIDR"
ip link set "$IFACE" up
ip addr flush dev "$IFACE" scope global 2>/dev/null || true
ip addr add "$CIDR" dev "$IFACE"

echo "[ok] Direct Ethernet link ready on $IFACE ($CIDR)"
if [ "$ROLE" = "host" ]; then
  echo "     On the compute node, run: sudo bash setup-direct-ethernet.sh node <IFACE> 10.88.0.2/24"
else
  echo "     Join your host with: python3 gemma_node_agent.py --join 10.88.0.1:8420 --code <6_DIGIT_CODE>"
fi
