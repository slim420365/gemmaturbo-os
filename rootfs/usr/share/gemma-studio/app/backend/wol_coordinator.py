"""Gemma Suite v12.3.4 — Automatic Wake-on-LAN (WoL) & Smart Sleep Coordination."""
from __future__ import annotations

import re
import socket
import time
from typing import Any

_LEASES: dict[str, float] = {}


def _clean_mac(mac: str) -> str:
    hex_only = re.sub(r"[^0-9a-fA-F]", "", mac or "")
    if len(hex_only) != 12:
        raise ValueError("MAC address must contain 12 hex characters (e.g. AA:BB:CC:DD:EE:FF).")
    return hex_only.upper()


def send_wol_magic_packet(mac: str, broadcast_ip: str = "255.255.255.255", port: int = 9, dry_run: bool = False) -> dict[str, Any]:
    try:
        clean = _clean_mac(mac)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    packet = bytes.fromhex("FF" * 6 + clean * 16)
    if dry_run:
        return {"ok": True, "dry_run": True, "mac": clean, "packet_bytes": len(packet), "broadcast": broadcast_ip, "port": port}
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.sendto(packet, (broadcast_ip, int(port)))
        return {"ok": True, "mac": clean, "packet_bytes": len(packet), "broadcast": broadcast_ip, "port": int(port)}
    except Exception as exc:
        return {"ok": False, "mac": clean, "error": str(exc)}


def update_sleep_guard(client_id: str, active: bool = True, ttl_sec: int = 300) -> dict[str, Any]:
    now = time.time()
    # Prune expired leases
    for k in [k for k, exp in _LEASES.items() if exp <= now]:
        _LEASES.pop(k, None)
    cid = (client_id or "mesh-client").strip()
    if active:
        _LEASES[cid] = now + max(15, min(int(ttl_sec), 3600))
    else:
        _LEASES.pop(cid, None)
    return {
        "ok": True,
        "sleep_inhibited": bool(_LEASES),
        "active_leases": len(_LEASES),
        "clients": sorted(_LEASES.keys()),
    }


def get_sleep_guard_status() -> dict[str, Any]:
    now = time.time()
    for k in [k for k, exp in _LEASES.items() if exp <= now]:
        _LEASES.pop(k, None)
    return {
        "ok": True,
        "sleep_inhibited": bool(_LEASES),
        "active_leases": len(_LEASES),
        "clients": sorted(_LEASES.keys()),
    }
