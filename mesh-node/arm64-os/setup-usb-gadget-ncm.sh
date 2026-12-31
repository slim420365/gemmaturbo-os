#!/usr/bin/env bash
# Configures USB-C Gadget Ethernet (NCM) on ARM64 Linux (10.77.0.2/24)
# Plug a plain USB-A to USB-C cable into your host PC (assign 10.77.0.1/24) for 5Gbps direct link.
set -euo pipefail
G="/sys/kernel/config/usb_gadget/gemma_ncm"
modprobe libcomposite 2>/dev/null || true
mountpoint -q /sys/kernel/config || mount -t configfs none /sys/kernel/config
[ -d "$G" ] && exit 0
mkdir -p "$G"
echo 0x1d6b > "$G/idVendor"
echo 0x0104 > "$G/idProduct"
mkdir -p "$G/strings/0x409" "$G/configs/c.1/strings/0x409" "$G/functions/ncm.usb0"
echo "gemma-node-01" > "$G/strings/0x409/serialnumber"
echo "Gemma Suite" > "$G/strings/0x409/manufacturer"
echo "ARM64 Linux Compute Node" > "$G/strings/0x409/product"
echo "NCM Network" > "$G/configs/c.1/strings/0x409/configuration"
ln -sf "$G/functions/ncm.usb0" "$G/configs/c.1/"
UDC="$(ls /sys/class/udc | head -n 1)"
[ -n "$UDC" ] && echo "$UDC" > "$G/UDC"
sleep 1
ip addr flush dev usb0 2>/dev/null || true
ip addr add 10.77.0.2/24 dev usb0 2>/dev/null || true
ip link set usb0 up 2>/dev/null || true
echo "[USB-NCM] Ready on 10.77.0.2/24"
