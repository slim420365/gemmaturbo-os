"""Gemma Suite v10.5.2 — Universal Mesh Fleet Rack & USB Hub Detector.

OS-neutral aggregator for ALL mesh nodes (Linux, Windows, macOS, ARM Linux,
Android legacy/modern) plus live USB hub / USB-to-Ethernet / USB-C tethering
link detection and safe remote node control forwarding (:8790).
"""
from __future__ import annotations

import json
import os
import pathlib
import platform
import socket
import time
import urllib.request
from typing import Any

from . import db

SUITE_VERSION = "10.5.2"
NODE_AGENT_PORT = 8790
RPC_SERVER_PORT = 50052
CLUSTER_CONFIG_PATH = db.DATA_DIR / "cluster_config.json"


def _local_ram_gb() -> tuple[float, float]:
    """Return (total_gb, free_gb) using stdlib only."""
    try:
        meminfo = pathlib.Path("/proc/meminfo")
        if meminfo.is_file():
            vals: dict[str, int] = {}
            for line in meminfo.read_text(encoding="utf-8", errors="ignore").splitlines():
                parts = line.split()
                if len(parts) >= 2 and parts[1].isdigit():
                    vals[parts[0].rstrip(":")] = int(parts[1])
            tot = vals.get("MemTotal", 0) / (1024 * 1024)
            avail = vals.get("MemAvailable", vals.get("MemFree", 0)) / (1024 * 1024)
            return round(tot, 1), round(avail, 1)
    except Exception:
        pass
    return 0.0, 0.0


def _local_temp_c() -> float | None:
    try:
        for z in sorted(pathlib.Path("/sys/class/thermal").glob("thermal_zone*/temp")):
            raw = z.read_text(encoding="utf-8", errors="ignore").strip()
            if raw.isdigit():
                val = int(raw)
                c = val / 1000.0 if val > 200 else float(val)
                if 5.0 <= c <= 125.0:
                    return round(c, 1)
    except Exception:
        pass
    return None


def _detect_lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def detect_usb_links() -> dict[str, Any]:
    """Detect connected USB hubs, USB-to-Ethernet adapters, and USB-C/RNDIS tethering links."""
    hubs: list[dict[str, str]] = []
    usb_nics: list[dict[str, str]] = []
    net_root = pathlib.Path("/sys/class/net")
    if net_root.is_dir():
        for iface in sorted(net_root.iterdir()):
            name = iface.name
            if name == "lo":
                continue
            try:
                dev_path = str((iface / "device").resolve())
            except Exception:
                dev_path = ""
            driver = ""
            try:
                drv = iface / "device" / "driver"
                if drv.exists():
                    driver = drv.resolve().name
            except Exception:
                pass
            state = "unknown"
            try:
                state = (iface / "operstate").read_text(encoding="utf-8", errors="ignore").strip()
            except Exception:
                pass
            is_usb = "/usb" in dev_path.lower() or name.startswith(("usb", "rndis")) or driver in (
                "r8152", "ax88179_178a", "asix", "cdc_ether", "cdc_ncm", "rndis_host", "usbnet"
            )
            if is_usb:
                kind = "usb_tether" if driver in ("rndis_host", "cdc_ncm") or name.startswith(("usb", "rndis")) else "usb_ethernet"
                usb_nics.append({"interface": name, "driver": driver or "usb", "state": state, "kind": kind})

    usb_root = pathlib.Path("/sys/bus/usb/devices")
    if usb_root.is_dir():
        for dev in sorted(usb_root.iterdir()):
            bclass = ""
            prod = ""
            try:
                bc_file = dev / "bDeviceClass"
                if bc_file.is_file():
                    bclass = bc_file.read_text(encoding="utf-8", errors="ignore").strip()
                if bclass == "09":  # USB Hub class
                    pf = dev / "product"
                    if pf.is_file():
                        prod = pf.read_text(encoding="utf-8", errors="ignore").strip()
                    hubs.append({"id": dev.name, "product": prod or "USB Hub"})
            except Exception:
                continue

    return {
        "ok": True,
        "platform": platform.system().lower(),
        "hub_count": len(hubs),
        "hubs": hubs,
        "usb_network_links": usb_nics,
        "direct_usb_ready": len(usb_nics) > 0,
        "tip": (
            "USB-Ethernet / USB-C link detected — ideal for <2 ms rpc_pool_ready mesh latency."
            if usb_nics
            else "Plug in a powered USB hub with USB-to-Ethernet or USB-C tethering for <2 ms wired mesh latency."
        ),
    }


def _classify_rtt(rtt_ms: float | None, online: bool) -> str:
    if not online:
        return "offline"
    if rtt_ms is None:
        return "online"
    if rtt_ms < 3.0:
        return "rpc_pool_ready"
    if rtt_ms <= 10.0:
        return "offload_recommended"
    return "offload_recommended_slow"


def _infer_platform(node: dict[str, Any]) -> str:
    dt = str(node.get("device_type") or node.get("platform") or node.get("os") or "").lower()
    if "android" in dt:
        return "android"
    if "win" in dt:
        return "windows"
    if "mac" in dt or "darwin" in dt:
        return "macos"
    if "arm" in dt or "aarch64" in dt or "node" in dt or "turbo" in dt:
        return "arm_linux"
    if "linux" in dt:
        return "linux"
    return dt or "linux"


def _load_saved_peers() -> list[dict[str, Any]]:
    if not CLUSTER_CONFIG_PATH.is_file():
        return []
    try:
        raw = json.loads(CLUSTER_CONFIG_PATH.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            peers = raw.get("nodes") or raw.get("peers") or []
            if isinstance(peers, list):
                return [p for p in peers if isinstance(p, dict)]
        elif isinstance(raw, list):
            return [p for p in raw if isinstance(p, dict)]
    except Exception:
        pass
    return []


def _probe_node(host: str, port: int, timeout: float = 0.8) -> tuple[bool, float | None, dict[str, Any]]:
    url = f"http://{host}:{port}/api/node/status"
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            if resp.status == 200:
                rtt = round((time.monotonic() - t0) * 1000.0, 2)
                try:
                    data = json.loads(resp.read().decode("utf-8", "ignore"))
                except Exception:
                    data = {}
                return True, rtt, data if isinstance(data, dict) else {}
    except Exception:
        pass
    return False, None, {}


def get_fleet_rack(probe: bool = True) -> dict[str, Any]:
    tot_ram, free_ram = _local_ram_gb()
    local_temp = _local_temp_c()
    usb = detect_usb_links()
    local_ip = _detect_lan_ip()
    sys_name = platform.system().lower()
    arch = platform.machine().lower()
    local_plat = "arm_linux" if sys_name == "linux" and ("arm" in arch or "aarch64" in arch) else sys_name

    nodes: list[dict[str, Any]] = [{
        "id": "local-host",
        "name": socket.gethostname() or "Primary Host",
        "platform": local_plat,
        "arch": arch,
        "host": local_ip,
        "port": int(os.environ.get("GEMMA_STUDIO_PORT", "8420")),
        "rpc_port": RPC_SERVER_PORT,
        "role": "host",
        "link_type": "usb_ethernet" if usb["direct_usb_ready"] else "local",
        "online": True,
        "rtt_ms": 0.2,
        "recommendation": "rpc_pool_ready",
        "ram_total_gb": tot_ram,
        "ram_free_gb": free_ram,
        "temp_c": local_temp,
        "battery_pct": None,
        "fan_mode": "smart",
        "oled_dim": False,
        "paused": False,
    }]

    for idx, peer in enumerate(_load_saved_peers()):
        host = str(peer.get("host") or peer.get("ip") or "").strip()
        if not host:
            continue
        port = int(peer.get("port") or NODE_AGENT_PORT)
        online, rtt, live = _probe_node(host, port) if probe else (bool(peer.get("online", False)), peer.get("rtt_ms"), {})
        nodes.append({
            "id": str(peer.get("id") or f"peer-{idx}"),
            "name": str(peer.get("name") or host),
            "platform": _infer_platform(peer),
            "arch": str(live.get("arch") or peer.get("arch") or ""),
            "host": host,
            "port": port,
            "rpc_port": int(peer.get("rpc_port") or RPC_SERVER_PORT),
            "role": str(live.get("mode") or peer.get("role") or "worker"),
            "link_type": str(peer.get("link_type") or "lan"),
            "online": online,
            "rtt_ms": rtt,
            "recommendation": _classify_rtt(rtt, online),
            "ram_total_gb": live.get("ram_total_gb", peer.get("ram_total_gb")),
            "ram_free_gb": live.get("ram_free_gb", peer.get("ram_free_gb")),
            "temp_c": live.get("temp_c", peer.get("temp_c")),
            "battery_pct": live.get("battery_pct", peer.get("battery_pct")),
            "fan_mode": live.get("fan_mode", peer.get("fan_mode")),
            "oled_dim": bool(live.get("oled_dim", False)),
            "paused": bool(live.get("paused", False)),
        })

    summary = {
        "total_nodes": len(nodes),
        "online_nodes": sum(1 for n in nodes if n["online"]),
        "rpc_pool_ready": sum(1 for n in nodes if n["recommendation"] == "rpc_pool_ready"),
        "wired_usb_links": len(usb["usb_network_links"]),
        "usb_hubs": usb["hub_count"],
        "total_free_ram_gb": round(sum(float(n.get("ram_free_gb") or 0) for n in nodes if n["online"]), 1),
    }
    return {"ok": True, "suite_version": SUITE_VERSION, "summary": summary, "usb": usb, "nodes": nodes}


def node_action(node_id: str, action: str, value: Any = None) -> dict[str, Any]:
    act = (action or "").strip().lower()
    if act not in ("dim", "wake", "pause", "resume", "ping", "mode"):
        return {"ok": False, "error": f"Unsupported action: {act}"}
    if node_id == "local-host":
        return {"ok": True, "node_id": node_id, "action": act, "detail": "Local host acknowledged."}
    target = None
    for idx, peer in enumerate(_load_saved_peers()):
        pid = str(peer.get("id") or f"peer-{idx}")
        if pid == node_id:
            target = peer
            break
    if target is None:
        return {"ok": False, "error": f"Node not found: {node_id}"}
    host = str(target.get("host") or target.get("ip") or "")
    port = int(target.get("port") or NODE_AGENT_PORT)
    if act == "ping":
        ok, rtt, _ = _probe_node(host, port)
        return {"ok": ok, "node_id": node_id, "action": act, "rtt_ms": rtt, "recommendation": _classify_rtt(rtt, ok)}
    endpoint_map = {
        "dim": ("/api/node/oled-dim", {"dim": True}),
        "wake": ("/api/node/oled-dim", {"dim": False}),
        "pause": ("/api/node/mode", {"mode": "idle"}),
        "resume": ("/api/node/mode", {"mode": "brain"}),
        "mode": ("/api/node/mode", {"mode": str(value or "brain")}),
    }
    path, body = endpoint_map[act]
    try:
        req = urllib.request.Request(
            f"http://{host}:{port}{path}",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=2.0) as resp:
            return {"ok": resp.status == 200, "node_id": node_id, "action": act, "status": resp.status}
    except Exception as exc:
        return {"ok": False, "node_id": node_id, "action": act, "error": str(exc)}
