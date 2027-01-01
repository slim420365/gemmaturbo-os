"""Gemma Studio v10.5.2 — Direct Ethernet, Multi-Link Priority/Failover & Smart Role Assignment."""
from __future__ import annotations

import ipaddress
import pathlib
import subprocess
import shutil
import re
import platform
import json
import socket
import time
from typing import Any
from urllib.parse import urlparse


LINK_PRIORITY = {
    "usb_ncm": 100,
    "direct_ethernet": 95,
    "lan": 80,
    "tailscale": 60,
    "other": 50,
}


def detect_wired_interfaces() -> list[dict[str, Any]]:
    """List wired network interfaces (Linux /sys/class/net primary; macOS & Windows fallbacks)."""
    sys_name = platform.system().lower()
    if sys_name == "linux":
        net_dir = pathlib.Path("/sys/class/net")
        if not net_dir.is_dir():
            return []
        out: list[dict[str, Any]] = []
        for entry in sorted(net_dir.iterdir()):
            name = entry.name
            if name == "lo" or name.startswith(("wl", "docker", "veth", "br-", "virbr", "tailscale", "tun")):
                continue
            if (entry / "wireless").exists():
                continue
            carrier = None
            speed = None
            try:
                c_txt = (entry / "carrier").read_text(encoding="utf-8").strip()
                carrier = (c_txt == "1")
            except Exception:
                pass
            try:
                s_txt = (entry / "speed").read_text(encoding="utf-8").strip()
                speed_i = int(s_txt)
                if speed_i > 0:
                    speed = speed_i
            except Exception:
                pass
            out.append({"interface": name, "carrier": carrier, "speed_mbps": speed, "os": "linux"})
        return out

    if sys_name == "darwin" and shutil.which("networksetup"):
        out = []
        try:
            raw = subprocess.check_output(
                ["networksetup", "-listallhardwareports"],
                text=True, stderr=subprocess.DEVNULL, timeout=3,
            )
            port_name = ""
            for line in raw.splitlines():
                line = line.strip()
                if line.startswith("Hardware Port:"):
                    port_name = line.split(":", 1)[1].strip()
                elif line.startswith("Device:"):
                    dev = line.split(":", 1)[1].strip()
                    low_p = port_name.lower()
                    if any(k in low_p for k in ("ethernet", "thunderbolt", "usb 10/", "lan")) and "wi-fi" not in low_p:
                        carrier = None
                        try:
                            ifc = subprocess.check_output(
                                ["ifconfig", dev], text=True, stderr=subprocess.DEVNULL, timeout=2
                            )
                            carrier = ("status: active" in ifc.lower())
                        except Exception:
                            pass
                        out.append({"interface": dev, "label": port_name, "carrier": carrier, "speed_mbps": None, "os": "darwin"})
        except Exception:
            pass
        return out

    if sys_name == "windows" and (shutil.which("powershell") or shutil.which("pwsh")):
        out = []
        ps = shutil.which("pwsh") or shutil.which("powershell")
        try:
            raw = subprocess.check_output(
                [ps, "-NoProfile", "-Command",
                 r"Get-NetAdapter | Where-Object { $_.MediaType -match '802\.3' -and $_.Virtual -eq $false } | Select-Object Name,Status,LinkSpeed | ConvertTo-Json -Compress"],
                text=True, stderr=subprocess.DEVNULL, timeout=5,
            ).strip()
            if raw:
                parsed = json.loads(raw)
                items = parsed if isinstance(parsed, list) else [parsed]
                for it in items:
                    name = str(it.get("Name") or "").strip()
                    if not name:
                        continue
                    status = str(it.get("Status") or "").lower()
                    spd_txt = str(it.get("LinkSpeed") or "")
                    speed = None
                    m_g = re.search(r"([0-9.]+)\s*Gbps", spd_txt, re.I)
                    m_m = re.search(r"([0-9.]+)\s*Mbps", spd_txt, re.I)
                    if m_g:
                        speed = int(float(m_g.group(1)) * 1000)
                    elif m_m:
                        speed = int(float(m_m.group(1)))
                    out.append({"interface": name, "carrier": (status == "up"), "speed_mbps": speed, "os": "windows"})
        except Exception:
            pass
        return out

    return []


def get_direct_ethernet_info() -> dict[str, Any]:
    """Return OS-neutral setup instructions and detected wired NICs for direct PC-to-PC Ethernet."""
    ifaces = detect_wired_interfaces()
    return {
        "ok": True,
        "version": "10.5.2",
        "subnet": "10.88.0.0/24",
        "host_ip": "10.88.0.1",
        "node_ip": "10.88.0.2",
        "interfaces": ifaces,
        "host_cmd": "sudo bash mesh-node/setup-direct-ethernet.sh host <IFACE> 10.88.0.1/24",
        "node_cmd": "sudo bash mesh-node/setup-direct-ethernet.sh node <IFACE> 10.88.0.2/24",
        "join_cmd": "python3 mesh-node/gemma_node_agent.py --join 10.88.0.1:8420 --code <6_DIGIT_CODE>",
        "note": "Modern NICs auto-sense direct Ethernet cables (no crossover cable needed). For 3+ wired nodes, use a Gigabit Ethernet switch instead of daisy-chaining.",
    }


def classify_link(url_or_host: str) -> str:
    """Classify a node URL/host into transport type for priority routing."""
    raw = str(url_or_host or "").strip()
    if not raw:
        return "other"
    host = urlparse(raw if "://" in raw else f"http://{raw}").hostname or raw
    if host.endswith(".ts.net"):
        return "tailscale"
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return "other"
    if ip in ipaddress.ip_network("10.77.0.0/24"):
        return "usb_ncm"
    if ip in ipaddress.ip_network("10.88.0.0/24"):
        return "direct_ethernet"
    if ip in ipaddress.ip_network("100.64.3.4/10"):
        return "tailscale"
    if ip.is_private or ip.is_loopback:
        return "lan"
    return "other"


def _probe_tcp(url_or_host: str, default_port: int = 8790, timeout: float = 0.6) -> tuple[bool, float | None]:
    raw = str(url_or_host or "").strip()
    parsed = urlparse(raw if "://" in raw else f"http://{raw}")
    host = parsed.hostname
    if not host:
        return False, None
    port = parsed.port or (443 if parsed.scheme == "https" else (80 if parsed.scheme == "http" and "://" in raw else default_port))
    t0 = time.monotonic()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True, round((time.monotonic() - t0) * 1000.0, 1)
    except OSError:
        return False, None


def rank_candidate_links(candidates: list[str], probe: bool = True, default_port: int = 8790, timeout: float = 0.6) -> list[dict[str, Any]]:
    """Score and sort candidate URLs by transport priority (wired > LAN > Tailscale) and reachability."""
    results: list[dict[str, Any]] = []
    for raw in candidates:
        u = str(raw or "").strip()
        if not u:
            continue
        ltype = classify_link(u)
        prio = LINK_PRIORITY.get(ltype, 50)
        reachable = None
        latency_ms = None
        if probe:
            reachable, latency_ms = _probe_tcp(u, default_port=default_port, timeout=timeout)
        results.append({
            "url": u,
            "link_type": ltype,
            "priority": prio,
            "reachable": reachable,
            "latency_ms": latency_ms,
        })
    results.sort(key=lambda r: (
        0 if r["reachable"] is not False else 1,
        -r["priority"],
        r["latency_ms"] if r["latency_ms"] is not None else 99999.0,
    ))
    return results


def select_best_link(candidates: list[str], probe: bool = True, default_port: int = 8790, timeout: float = 0.6) -> dict[str, Any]:
    """Select the fastest reachable link with ordered failover list."""
    ranked = rank_candidate_links(candidates, probe=probe, default_port=default_port, timeout=timeout)
    best = next((r for r in ranked if r["reachable"] is True), None) if probe else (ranked[0] if ranked else None)
    if best is None and ranked:
        best = ranked[0]
    return {
        "ok": bool(best),
        "selected": best,
        "fallbacks": [r for r in ranked if r is not best],
        "ranked": ranked,
    }


def recommend_node_role(
    cpu_cores: int = 0,
    ram_gb: float = 0.0,
    has_gpu: bool = False,
    link_type: str = "lan",
    latency_ms: float | None = None,
    is_thin_client: bool = False,
) -> dict[str, Any]:
    """Weakest-link guard: assign fast peers to primary_rpc and slower/older boxes to background_helper."""
    if is_thin_client:
        return {
            "ok": True,
            "role": "thin_client",
            "allow_in_main_rpc": False,
            "warning": None,
            "reason": "Headset/mobile/browser device acts as a zero-inference thin client.",
        }
    ltype = str(link_type or "lan").lower()
    reasons: list[str] = []
    slow_flags: list[str] = []

    if ram_gb and ram_gb <= 8.5 and not has_gpu:
        slow_flags.append(f"limited RAM ({ram_gb:.1f} GB, no GPU)")
    if cpu_cores and cpu_cores <= 4 and not has_gpu:
        slow_flags.append(f"low core count ({cpu_cores} cores, no GPU)")
    if ltype == "tailscale" and (latency_ms is None or latency_ms >= 25):
        slow_flags.append("high-latency remote Tailscale hop")
    if latency_ms is not None and latency_ms >= 35:
        slow_flags.append(f"high network latency ({latency_ms:.1f} ms)")

    if slow_flags:
        return {
            "ok": True,
            "role": "background_helper",
            "allow_in_main_rpc": False,
            "warning": "Weakest-link guard: putting this node in the main RPC chain may slow single-chat generation.",
            "reason": "Best assigned to embeddings, RAG indexing, or small helper models due to: " + "; ".join(slow_flags) + ".",
        }

    if has_gpu:
        reasons.append("dedicated/capable GPU")
    if ram_gb >= 16:
        reasons.append(f"{ram_gb:.1f} GB RAM")
    if ltype in ("usb_ncm", "direct_ethernet", "lan"):
        reasons.append(f"low-latency {ltype} link")
    return {
        "ok": True,
        "role": "primary_rpc",
        "allow_in_main_rpc": True,
        "warning": None,
        "reason": "Qualified for main model RPC pool (" + (", ".join(reasons) if reasons else "balanced peer") + ").",
    }
