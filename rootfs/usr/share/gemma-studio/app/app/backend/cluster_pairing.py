"""Gemma Studio v8.6.1 — One-Tap Multi-Node Cluster Pairing & Median RTT Health.

Measures a 3-sample median TCP RTT per node so single Wi-Fi spikes do not
misclassify a fast Ethernet/USB-C link. Labels:
  - < 3.0 ms:   "RPC Pool Ready" (green)
  - 3.0-10 ms:  "Offload Recommended" (amber)
  - > 10.0 ms:  "Offload Recommended (High Latency)" (orange)
  - offline:    "Offline" (muted)
Also checks whether the worker's RPC port (default 50052) is actively listening.
"""
from __future__ import annotations

import secrets
import socket
import statistics
import time
from typing import Any

from . import compute_mesh, ecosystem_config, qr_inline

_PIN_TTL_S = 300
_ACTIVE_PIN: dict[str, Any] = {}


def _local_ips() -> list[str]:
    ips: list[str] = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ips.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except OSError:
        pass
    return ips or ["127.0.0.1"]


def _measure_rtt_ms(host: str, port: int, timeout: float = 0.5, samples: int = 3) -> float | None:
    times: list[float] = []
    for _ in range(max(1, samples)):
        t0 = time.perf_counter()
        try:
            with socket.create_connection((host, port), timeout=timeout):
                times.append((time.perf_counter() - t0) * 1000.0)
        except OSError:
            continue
    if not times:
        return None
    return round(statistics.median(times), 2)


def _port_open(host: str, port: int, timeout: float = 0.35) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _classify_link(rtt_ms: float | None) -> tuple[str, str]:
    if rtt_ms is None:
        return "offline", "Offline"
    if rtt_ms < 3.0:
        return "rpc_pool_ready", "RPC Pool Ready"
    if rtt_ms <= 10.0:
        return "offload_recommended", "Offload Recommended"
    return "offload_recommended_slow", "Offload Recommended (High Latency)"


def create_pairing_session(studio_port: int = 8420, agent_port: int = 8790, rpc_port: int = 50052) -> dict[str, Any]:
    """Generate a 5-minute 6-digit PIN and QR-ready JSON payload for one-tap pairing."""
    global _ACTIVE_PIN
    cfg = compute_mesh._ensure_config()
    token = str(cfg.get("pairing_token") or "")
    pin = f"{secrets.randbelow(1_000_000):06d}"
    expires_at = time.time() + _PIN_TTL_S
    ips = _local_ips()
    host_urls = [f"http://{ip}:{studio_port}" for ip in ips]

    _ACTIVE_PIN = {
        "pin": pin,
        "expires_at": expires_at,
        "created_at": time.time(),
    }

    payload = {
        "ecosystem": "gemma-suite",
        "protocol": "1.0",
        "host_name": socket.gethostname(),
        "mdns_hostname": get_mdns_hostname(),
        "host_urls": host_urls,
        "agent_port": agent_port,
        "studio_port": studio_port,
        "rpc_port": rpc_port,
        "mdns_service": "_gemma-node._tcp",
        "mdns_hostname": get_mdns_hostname(),
        "pin": pin,
        "expires_at": int(expires_at),
    }
    return {
        "ok": True,
        "pin": pin,
        "expires_at": int(expires_at),
        "ttl_seconds": _PIN_TTL_S,
        "primary_url": host_urls[0],
        "qr_payload": payload,
        "qr_uri": f"gemma://pair?h={ips[0]}:{studio_port}&p={pin}",
        "qr_svg": qr_inline.generate_qr_svg(f"gemma://pair?h={ips[0]}:{studio_port}&p={pin}", module_px=4, quiet=2),
        "pairing_token_hint": f"{token[:6]}…" if len(token) >= 6 else "",
    }


def confirm_pairing_request(
    *,
    pin: str,
    name: str,
    host: str,
    port: int = 8790,
    rpc_port: int = 50052,
    device_type: str = "desktop",
    link_type: str = "lan",
) -> dict[str, Any]:
    """Validate PIN, register joining device in saved_nodes, and return shared token."""
    clean_pin = str(pin or "").strip()
    if not _ACTIVE_PIN or time.time() > float(_ACTIVE_PIN.get("expires_at", 0)):
        return {"ok": False, "error": "Pairing PIN expired. Generate a new one on the primary host."}
    if not secrets.compare_digest(clean_pin, str(_ACTIVE_PIN.get("pin", ""))):
        return {"ok": False, "error": "Invalid pairing PIN."}

    cfg = compute_mesh._ensure_config()
    token = str(cfg.get("pairing_token") or "")
    saved = list(cfg.get("saved_nodes") or [])
    node_id = f"{host.strip()}:{int(port)}"
    clean_name = name.strip() or node_id

    existing = next((n for n in saved if n.get("id") == node_id or n.get("host") == host.strip()), None)
    entry = {
        "id": node_id,
        "name": clean_name,
        "host": host.strip(),
        "port": int(port),
        "rpc_port": int(rpc_port),
        "device_type": device_type.strip().lower() or "desktop",
        "link_type": link_type.strip().lower() or "lan",
        "enabled": True,
        "paired_at": int(time.time()),
    }
    if existing:
        saved = [entry if n is existing else n for n in saved]
    else:
        saved.append(entry)

    cfg["saved_nodes"] = saved
    compute_mesh._save_config(cfg)
    ecosystem_config.sync_from_mesh(cfg)

    return {
        "ok": True,
        "paired_node": entry,
        "pairing_token": token,
        "cluster_size": len(saved) + 1,
        "peers": saved,
    }


def get_cluster_status() -> dict[str, Any]:
    """Return all saved peers with 3-sample median RTT, badge labels, and RPC port check."""
    cfg = compute_mesh._ensure_config()
    peers: list[dict[str, Any]] = []
    pool_ready_hosts: list[str] = []

    for node in cfg.get("saved_nodes") or []:
        host = str(node.get("host") or "")
        port = int(node.get("port") or 8790)
        rpc_port = int(node.get("rpc_port") or 50052)
        rtt = _measure_rtt_ms(host, port) if host else None
        rpc_open = _port_open(host, rpc_port) if (host and rtt is not None) else False
        rec, label = _classify_link(rtt)
        if rec == "rpc_pool_ready" and node.get("enabled", True):
            pool_ready_hosts.append(f"{host}:{rpc_port}")
        peers.append({
            **node,
            "online": rtt is not None,
            "rtt_ms": rtt,
            "rpc_port_open": rpc_open,
            "recommendation": rec,
            "badge_label": label,
            "rpc_endpoint": f"{host}:{rpc_port}",
        })

    return {
        "ok": True,
        "ecosystem": "gemma-suite",
        "protocol": "1.0",
        "host_name": socket.gethostname(),
        "mdns_hostname": get_mdns_hostname(),
        "local_ips": _local_ips(),
        "peer_count": len(peers),
        "online_count": sum(1 for p in peers if p["online"]),
        "pool_ready_count": len(pool_ready_hosts),
        "rpc_arg": ",".join(pool_ready_hosts),
        "peers": peers,
        "pin_active": bool(_ACTIVE_PIN and time.time() < float(_ACTIVE_PIN.get("expires_at", 0))),
    }


def get_mdns_hostname(hostname: str | None = None) -> str:
    """Return standardized collision-free mDNS discovery label: gemma-node-<short-id>.local."""
    import hashlib as _hashlib
    raw = (hostname or socket.gethostname() or "host").strip().lower()
    short_id = _hashlib.sha256(raw.encode("utf-8")).hexdigest()[:6]
    return f"gemma-node-{short_id}.local"
