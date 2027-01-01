"""Gemma Studio v7.1 — Smart Compute Mesh Manager (Auto + Offload + llama.cpp RPC Pool).

Zero background polling when idle: scans USB-C (`adb` + USB Gadget NCM),
mDNS LAN, and saved Tailscale/LAN nodes on demand, enforces handheld thermal
and battery safety guardrails, remotely switches nodes between Fast Offload
and Big Brain RPC Pool in Smart Auto mode, and cleanly tears down any local
RPC coordinator when switching modes or closing Gemma Studio.
"""
from __future__ import annotations

import asyncio
import io
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import time
import zipfile
from pathlib import Path
from typing import Any, AsyncIterator

import httpx

CONFIG_DIR = Path.home() / ".config" / "gemma-studio"
MESH_STATE_PATH = CONFIG_DIR / "compute_mesh.json"
MESH_NODE_DIR = Path(__file__).resolve().parents[2] / "mesh-node"

VALID_MODES = ("off", "auto", "offload", "pool")

DEFAULT_CONFIG: dict[str, Any] = {
    "mode": "off",  # "off" | "auto" | "offload" | "pool"
    "pairing_token": "",
    "pinned_node_id": "",
    "max_temp_c": 82,
    "min_battery_pct": 20,
    "pool_model_path": "",
    "pool_port": 8795,
    "saved_nodes": [],  # [{id, name, host, port, link_type, enabled}]
}

_RPC_PROC: subprocess.Popen[Any] | None = None
_LAST_SCAN_NODES: list[dict[str, Any]] = []
_LAST_SCAN_AT: float = 0.0
_ADB_PORT_MAP: dict[str, tuple[int, int, int]] = {}  # serial -> (agent_port, llama_port, rpc_port)


def _ensure_config() -> dict[str, Any]:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    cfg = dict(DEFAULT_CONFIG)
    if MESH_STATE_PATH.exists():
        try:
            loaded = json.loads(MESH_STATE_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                cfg.update(loaded)
        except Exception:
            pass
    if not cfg.get("pairing_token"):
        cfg["pairing_token"] = secrets.token_hex(12)
        _save_config(cfg)
    if cfg.get("mode") not in VALID_MODES:
        cfg["mode"] = "off"
    return cfg


def _save_config(cfg: dict[str, Any]) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = MESH_STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    tmp.replace(MESH_STATE_PATH)


def get_mesh_config() -> dict[str, Any]:
    return _ensure_config()


def update_mesh_config(patch: dict[str, Any]) -> dict[str, Any]:
    cfg = _ensure_config()
    if "mode" in patch and patch["mode"] in VALID_MODES:
        new_mode = patch["mode"]
        if new_mode in ("off", "offload"):
            stop_rpc_pool()
        cfg["mode"] = new_mode
    if "pinned_node_id" in patch:
        cfg["pinned_node_id"] = str(patch["pinned_node_id"] or "")
    if "max_temp_c" in patch:
        try:
            cfg["max_temp_c"] = max(55, min(98, int(patch["max_temp_c"])))
        except (ValueError, TypeError):
            pass
    if "min_battery_pct" in patch:
        try:
            cfg["min_battery_pct"] = max(5, min(80, int(patch["min_battery_pct"])))
        except (ValueError, TypeError):
            pass
    if "pool_model_path" in patch:
        cfg["pool_model_path"] = str(patch["pool_model_path"] or "").strip()
    if "regenerate_token" in patch and patch["regenerate_token"]:
        cfg["pairing_token"] = secrets.token_hex(12)
    _save_config(cfg)
    return cfg


def add_or_update_saved_node(
    name: str,
    host: str,
    port: int = 8790,
    link_type: str = "LAN",
    enabled: bool = True,
) -> dict[str, Any]:
    cfg = _ensure_config()
    host_clean = host.strip()
    if not host_clean:
        raise ValueError("Host/IP is required")
    port_int = max(1, min(65535, int(port)))
    node_id = f"saved:{host_clean}:{port_int}"
    inferred_link = link_type
    if host_clean.startswith("100."):
        inferred_link = "Tailscale"
    elif host_clean.startswith("10.77.") or host_clean in ("127.0.0.1", "localhost"):
        inferred_link = "USB"
    nodes = [n for n in cfg.get("saved_nodes", []) if n.get("id") != node_id]
    entry = {
        "id": node_id,
        "name": (name or host_clean).strip()[:48],
        "host": host_clean,
        "port": port_int,
        "link_type": inferred_link,
        "enabled": bool(enabled),
    }
    nodes.append(entry)
    cfg["saved_nodes"] = nodes
    _save_config(cfg)
    return entry


def set_node_enabled(node_id: str, enabled: bool) -> dict[str, Any]:
    cfg = _ensure_config()
    found = False
    for n in cfg.get("saved_nodes", []):
        if n.get("id") == node_id:
            n["enabled"] = bool(enabled)
            found = True
    if not found:
        overrides = dict(cfg.get("node_overrides") or {})
        overrides[node_id] = bool(enabled)
        cfg["node_overrides"] = overrides
    _save_config(cfg)
    for n in _LAST_SCAN_NODES:
        if n.get("id") == node_id:
            n["enabled"] = bool(enabled)
    return cfg


def remove_saved_node(node_id: str) -> dict[str, Any]:
    cfg = _ensure_config()
    cfg["saved_nodes"] = [n for n in cfg.get("saved_nodes", []) if n.get("id") != node_id]
    if cfg.get("pinned_node_id") == node_id:
        cfg["pinned_node_id"] = ""
    _save_config(cfg)
    return cfg


def estimate_model_ram_gb(model_name: str, pool_model_path: str = "") -> float:
    """Estimate RAM/VRAM needed (with context headroom) for Smart Auto routing."""
    if pool_model_path:
        p = Path(pool_model_path).expanduser()
        if p.exists() and p.is_file():
            try:
                return round((p.stat().st_size / (1024 ** 3)) * 1.18 + 0.8, 1)
            except Exception:
                pass
    low = (model_name or "").lower()
    m = re.search(r"(\d+(?:\.\d+)?)\s*b\b", low)
    if m:
        params_b = float(m.group(1))
        # Q4_K_M ~ 0.65 GB/B + KV/context breathing room
        return round(params_b * 0.68 + 1.2, 1)
    return 4.5


def _detect_host_ips() -> dict[str, str]:
    lan_ip = ""
    ts_ip = ""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        lan_ip = s.getsockname()[0]
        s.close()
    except Exception:
        pass
    if shutil.which("tailscale"):
        try:
            out = subprocess.check_output(["tailscale", "ip", "-4"], text=True, timeout=2.0).strip()
            if out:
                ts_ip = out.splitlines()[0].strip()
        except Exception:
            pass
    return {"lan_ip": lan_ip, "tailscale_ip": ts_ip}


def _discover_adb_usb_candidates() -> list[dict[str, Any]]:
    if not shutil.which("adb"):
        return []
    candidates: list[dict[str, Any]] = []
    try:
        out = subprocess.check_output(["adb", "devices", "-l"], text=True, timeout=2.5)
    except Exception:
        return []
    base_port = 18790
    idx = 0
    for line in out.splitlines()[1:]:
        parts = line.split()
        if len(parts) < 2 or parts[1] != "device":
            continue
        serial = parts[0]
        model_match = re.search(r"model:(\S+)", line)
        label = (model_match.group(1).replace("_", " ") if model_match else serial)
        if serial in _ADB_PORT_MAP:
            ag_p, ll_p, rpc_p = _ADB_PORT_MAP[serial]
        else:
            ag_p = base_port + idx * 10
            ll_p = ag_p + 1
            rpc_p = ag_p + 2
            _ADB_PORT_MAP[serial] = (ag_p, ll_p, rpc_p)
        idx += 1
        try:
            subprocess.run(["adb", "-s", serial, "forward", f"tcp:{ag_p}", "tcp:8790"], check=False, timeout=2.0, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(["adb", "-s", serial, "forward", f"tcp:{ll_p}", "tcp:8791"], check=False, timeout=2.0, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(["adb", "-s", serial, "forward", f"tcp:{rpc_p}", "tcp:50052"], check=False, timeout=2.0, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            continue
        candidates.append({
            "id": f"usb-adb:{serial}",
            "name": f"{label} (USB)",
            "host": "127.0.0.1",
            "port": ag_p,
            "llama_port_override": ll_p,
            "rpc_port_override": rpc_p,
            "link_type": "USB 5Gbps",
            "source": "adb",
        })
    return candidates


def _discover_usb_gadget_candidates() -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    if not shutil.which("ip"):
        return candidates
    try:
        out = subprocess.check_output(["ip", "-4", "-o", "addr", "show"], text=True, timeout=1.5)
        if "10.77.0." in out:
            candidates.append({
                "id": "usb-ncm:10.77.0.2",
                "name": "ARM Linux Node (USB-C)",
                "host": "10.77.0.2",
                "port": 8420,
                "link_type": "USB-C NCM",
                "source": "usb-ncm",
            })
    except Exception:
        pass
    return candidates


def _discover_mdns_candidates() -> list[dict[str, Any]]:
    if not shutil.which("avahi-browse"):
        return []
    candidates: list[dict[str, Any]] = []
    try:
        out = subprocess.check_output(
            ["avahi-browse", "-r", "-t", "-p", "_gemma-node._tcp"],
            text=True,
            timeout=2.0,
            stderr=subprocess.DEVNULL,
        )
        seen: set[str] = set()
        for line in out.splitlines():
            if not line.startswith("="):
                continue
            cols = line.split(";")
            if len(cols) < 9:
                continue
            svc_name, addr, port_s = cols[3], cols[7], cols[8]
            if ":" in addr:
                continue
            key = f"{addr}:{port_s}"
            if key in seen:
                continue
            seen.add(key)
            candidates.append({
                "id": f"mdns:{key}",
                "name": svc_name.replace("\\032", " "),
                "host": addr,
                "port": int(port_s) if port_s.isdigit() else 8790,
                "link_type": "LAN",
                "source": "mdns",
            })
    except Exception:
        pass
    return candidates


def _evaluate_guardrails(node: dict[str, Any], cfg: dict[str, Any]) -> tuple[bool, str]:
    if not node.get("online"):
        return False, "Offline"
    max_t = int(cfg.get("max_temp_c", 82))
    min_b = int(cfg.get("min_battery_pct", 20))
    temp = node.get("temp_c")
    if isinstance(temp, (int, float)) and temp >= max_t:
        return False, f"Thermal ceiling ({int(temp)}°C ≥ {max_t}°C)"
    batt = node.get("battery_pct")
    charging = node.get("charging")
    if isinstance(batt, (int, float)) and (charging is False) and batt <= min_b:
        return False, f"Low battery ({int(batt)}% ≤ {min_b}%)"
    return True, "Ready"


async def _probe_node(cand: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any]:
    host = cand["host"]
    port = int(cand.get("port", 8790))
    token = cfg.get("pairing_token", "")
    headers = {"X-Mesh-Token": token} if token else {}
    t0 = time.perf_counter()
    url = f"http://{host}:{port}/api/node/status"
    overrides = cfg.get("node_overrides") or {}
    enabled = cand.get("enabled", overrides.get(cand["id"], True))
    base = {
        "id": cand["id"],
        "name": cand.get("name") or host,
        "host": host,
        "port": port,
        "link_type": cand.get("link_type", "LAN"),
        "source": cand.get("source", "saved"),
        "enabled": bool(enabled),
        "pinned": cfg.get("pinned_node_id") == cand["id"],
        "online": False,
        "healthy": False,
        "health_reason": "Offline",
        "latency_ms": None,
        "ram_total_gb": None,
        "ram_free_gb": None,
        "temp_c": None,
        "battery_pct": None,
        "charging": None,
        "gpu": None,
        "arch": None,
        "os": None,
        "mode": "offload",
        "role": "compute",
        "models": [],
        "llama_port": cand.get("llama_port_override") or 8791,
        "rpc_port": cand.get("rpc_port_override") or 50052,
        "rpc_ready": False,
        "llama_ready": False,
        "thermal_profile": "balanced",
    }
    probe_targets: list[tuple[int, str, str]] = []
    if port == 8420:
        probe_targets = [(8420, "/api/health", "studio"), (8421, "/api/node/status", "node"), (8790, "/api/node/status", "node")]
    else:
        probe_targets = [(port, "/api/node/status", "node"), (8420, "/api/health", "studio"), (8421, "/api/node/status", "node")]

    timeout_s = 0.85 if cand.get("source") == "arp-neighbor" else 1.8
    try:
        async with httpx.AsyncClient(timeout=timeout_s) as client:
            for p_try, path_try, kind in probe_targets:
                try:
                    t_try = time.perf_counter()
                    r = await client.get(f"http://{host}:{p_try}{path_try}", headers=headers)
                    if r.status_code == 200:
                        data = r.json()
                        lat = int((time.perf_counter() - t_try) * 1000)
                        if kind == "studio":
                            if not (isinstance(data, dict) and ("status" in data or "version" in data or "ollama" in data)):
                                continue
                            peer_models: list[str] = []
                            ram_tot = data.get("ram_total_gb") or 16.0
                            ram_free = data.get("ram_free_gb") or 8.0
                            try:
                                mr = await client.get(f"http://{host}:{p_try}/v1/models", headers=headers)
                                if mr.status_code == 200:
                                    mdata = mr.json()
                                    peer_models = [
                                        str(item.get("id")) for item in (mdata.get("data") or [])
                                        if isinstance(item, dict) and item.get("id")
                                    ]
                            except Exception:
                                pass
                            try:
                                rr = await client.get(f"http://{host}:{p_try}/api/system/ram-status", headers=headers)
                                if rr.status_code == 200:
                                    rdata = rr.json()
                                    if rdata.get("total_gb"):
                                        ram_tot = round(float(rdata["total_gb"]), 1)
                                    if rdata.get("available_gb") is not None:
                                        ram_free = round(float(rdata["available_gb"]), 1)
                            except Exception:
                                pass
                            base.update({
                                "port": p_try,
                                "llama_port": p_try,
                                "online": True,
                                "latency_ms": lat,
                                "peer_type": "Gemma Studio",
                                "name": data.get("hostname") or data.get("name") or (base["name"] if not base["name"].startswith("LAN Device") else f"Gemma Studio ({host})"),
                                "mode": "offload",
                                "role": "studio-peer",
                                "ram_total_gb": ram_tot,
                                "ram_free_gb": ram_free,
                                "os": data.get("os") or "Linux",
                                "models": peer_models,
                                "llama_ready": True,
                            })
                            break
                        else:
                            base.update({
                                "port": p_try,
                                "online": True,
                                "latency_ms": lat,
                                "peer_type": "Node Agent",
                                "name": data.get("name") or base["name"],
                                "mode": data.get("mode") or "offload",
                                "role": str(data.get("role") or ("bench" if data.get("mode") == "bench" else "compute")),
                                "ram_total_gb": data.get("ram_total_gb"),
                                "ram_free_gb": data.get("ram_free_gb"),
                                "temp_c": data.get("temp_c"),
                                "battery_pct": data.get("battery_pct"),
                                "charging": data.get("charging"),
                                "gpu": data.get("gpu"),
                                "arch": data.get("arch"),
                                "os": data.get("os"),
                                "models": data.get("models") or [],
                                "llama_port": cand.get("llama_port_override") or data.get("llama_port") or 8791,
                                "rpc_port": cand.get("rpc_port_override") or data.get("rpc_port") or 50052,
                                "rpc_ready": bool(data.get("rpc_ready")),
                                "llama_ready": bool(data.get("llama_ready")),
                                "thermal_profile": data.get("thermal_profile") or "balanced",
                            })
                            break
                    elif r.status_code == 401:
                        base["health_reason"] = "Token mismatch — re-pair node"
                        return base
                except Exception:
                    continue
    except Exception:
        return base

    healthy, reason = _evaluate_guardrails(base, cfg)
    bench = (cfg.get("node_benchmarks") or {}).get(cand["id"]) or {}
    base["measured_tok_s"] = bench.get("tok_s")
    base["measured_ttft_ms"] = bench.get("ttft_ms")
    base["healthy"] = healthy
    base["health_reason"] = reason
    return base


async def remote_set_node_mode(node_id: str, target_mode: str) -> dict[str, Any]:
    """Remotely flip an online node between offload, pool, standalone, or idle."""
    cfg = _ensure_config()
    node = next((n for n in _LAST_SCAN_NODES if n.get("id") == node_id), None)
    if not node or not node.get("online"):
        return {"ok": False, "error": "Node is offline or not scanned yet."}
    headers = {"X-Mesh-Token": cfg.get("pairing_token", "")} if cfg.get("pairing_token") else {}
    url = f"http://{node['host']}:{node['port']}/api/node/mode"
    try:
        async with httpx.AsyncClient(timeout=3.5) as client:
            r = await client.post(url, headers=headers, json={"mode": target_mode})
            res = r.json()
            if r.status_code == 200 and res.get("ok"):
                node["mode"] = target_mode
                node["llama_ready"] = target_mode in ("offload", "standalone")
                node["rpc_ready"] = target_mode == "pool"
            return res
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


async def scan_nodes(force: bool = True) -> dict[str, Any]:
    global _LAST_SCAN_NODES, _LAST_SCAN_AT
    cfg = _ensure_config()
    if (not force) and _LAST_SCAN_NODES and (time.time() - _LAST_SCAN_AT < 15):
        nodes = _LAST_SCAN_NODES
    else:
        candidates: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        local_ips = _local_ip_set()
        seen_hosts: set[str] = set()
        for c in (
            [{**n, "source": "saved"} for n in cfg.get("saved_nodes", [])]
            + _discover_adb_usb_candidates()
            + _discover_usb_gadget_candidates()
            + _discover_udp_beacon_candidates()
            + _discover_tailscale_candidates()
            + _discover_mdns_candidates()
            + _discover_arp_neighbor_candidates()
        ):
            chost = str(c.get("host") or "").strip()
            if not chost or chost in local_ips:
                continue
            if chost in seen_hosts:
                continue
            if c["id"] not in seen_ids:
                seen_ids.add(c["id"])
                seen_hosts.add(chost)
                candidates.append(c)

        if candidates:
            probed = list(await asyncio.gather(*(_probe_node(c, cfg) for c in candidates)))
            # Keep all saved nodes (even if offline) + only ONLINE auto-discovered peers (no dead ARP clutter)
            raw_nodes = [n for n in probed if n.get("source") == "saved" or n.get("online")]
            # Final dedup by (host) and by normalized peer name so a device like Lego-Deck never renders twice
            deduped: list[dict[str, Any]] = []
            by_host: dict[str, int] = {}
            by_name: dict[str, int] = {}
            for n in raw_nodes:
                nhost = str(n.get("host") or "").strip().lower()
                nname = re.sub(r"[^a-z0-9]+", "", str(n.get("name") or "").lower())
                existing_idx = by_host.get(nhost)
                if existing_idx is None and nname and nname not in ("gemmastudio", "landevice"):
                    existing_idx = by_name.get(nname)
                if existing_idx is not None:
                    cur = deduped[existing_idx]
                    # Prefer online node; preserve saved source & pinned/enabled flags
                    if n.get("online") and not cur.get("online"):
                        merged = dict(n)
                        if cur.get("source") == "saved":
                            merged["source"] = "saved"
                            merged["enabled"] = cur.get("enabled", True)
                            merged["pinned"] = cur.get("pinned", False)
                        deduped[existing_idx] = merged
                    elif cur.get("source") != "saved" and n.get("source") == "saved":
                        cur["source"] = "saved"
                        cur["enabled"] = n.get("enabled", True)
                        cur["pinned"] = n.get("pinned", False)
                    continue
                idx = len(deduped)
                deduped.append(n)
                if nhost:
                    by_host[nhost] = idx
                if nname and nname not in ("gemmastudio", "landevice"):
                    by_name[nname] = idx
            nodes = deduped
        else:
            nodes = []
        _LAST_SCAN_NODES = nodes
        _LAST_SCAN_AT = time.time()

    online_nodes = [n for n in nodes if n.get("online")]
    healthy_enabled = [n for n in nodes if n.get("online") and n.get("healthy") and n.get("enabled")]
    pooled_ram = round(sum(float(n.get("ram_free_gb") or 0) for n in healthy_enabled), 1)
    return {
        "ok": True,
        "config": cfg,
        "host_ips": _detect_host_ips(),
        "nodes": nodes,
        "summary": {
            "total": len(nodes),
            "online": len(online_nodes),
            "healthy_enabled": len(healthy_enabled),
            "pooled_free_gb": pooled_ram,
            "rpc_pool_running": is_rpc_pool_running(),
        },
    }


def is_rpc_pool_running() -> bool:
    return _RPC_PROC is not None and _RPC_PROC.poll() is None


def stop_rpc_pool() -> dict[str, Any]:
    global _RPC_PROC
    if _RPC_PROC is not None:
        try:
            _RPC_PROC.terminate()
            _RPC_PROC.wait(timeout=3)
        except Exception:
            try:
                _RPC_PROC.kill()
            except Exception:
                pass
        _RPC_PROC = None
    return {"ok": True, "running": False}


def start_rpc_pool(model_path: str | None = None) -> dict[str, Any]:
    global _RPC_PROC
    cfg = _ensure_config()
    mpath = (model_path or cfg.get("pool_model_path") or "").strip()
    if not mpath or not Path(mpath).expanduser().exists():
        return {"ok": False, "error": "Set a local GGUF model path for Big Brain Pool first."}
    llama_bin = shutil.which("llama-server")
    if not llama_bin:
        return {"ok": False, "error": "llama-server not found in PATH on host PC. Install llama.cpp with -DGGML_RPC=ON."}

    rpc_endpoints = [
        f"{n['host']}:{n['rpc_port']}"
        for n in _LAST_SCAN_NODES
        if n.get("online") and n.get("healthy") and n.get("enabled") and n.get("rpc_ready")
    ]
    if not rpc_endpoints:
        return {"ok": False, "error": "No online nodes with rpc-server ready. Scan nodes first."}

    stop_rpc_pool()
    port = int(cfg.get("pool_port", 8795))
    cmd = [
        llama_bin,
        "-m", str(Path(mpath).expanduser()),
        "--rpc", ",".join(rpc_endpoints),
        "--host", "127.0.0.1",
        "--port", str(port),
        "-ngl", "99",
    ]
    _RPC_PROC = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return {"ok": True, "running": True, "port": port, "rpc_endpoints": rpc_endpoints}


def _link_rank(link_type: str) -> int:
    lt = (link_type or "").lower()
    if "usb" in lt:
        return 3
    if "lan" in lt:
        return 2
    return 1


def _pick_best_offload_node(candidates: list[dict[str, Any]], pinned_id: str) -> dict[str, Any] | None:
    if not candidates:
        return None
    pinned = next((n for n in candidates if n["id"] == pinned_id), None)
    if pinned:
        return pinned
    ordered = sorted(
        candidates,
        key=lambda n: (
            float(n.get("measured_tok_s") or 0),
            _link_rank(n.get("link_type", "")),
            float(n.get("ram_free_gb") or 0),
        ),
        reverse=True,
    )
    return ordered[0]


async def prepare_smart_route(requested_model: str) -> dict[str, Any] | None:
    """Resolve (and in Smart Auto mode, remotely prepare) the optimal compute route."""
    cfg = _ensure_config()
    mode = cfg.get("mode", "off")
    if mode == "off":
        return None

    if not _LAST_SCAN_NODES:
        await scan_nodes(force=True)

    healthy_enabled = [
        n for n in _LAST_SCAN_NODES
        if n.get("online") and n.get("healthy") and n.get("enabled")
    ]
    if not healthy_enabled:
        return None

    # 1. Explicit Big Brain Pool mode
    if mode == "pool":
        if not is_rpc_pool_running():
            for n in healthy_enabled:
                if not n.get("rpc_ready"):
                    await remote_set_node_mode(n["id"], "pool")
            res = start_rpc_pool()
            if not res.get("ok"):
                return None
        return {
            "mode": "pool",
            "strategy_label": "Big Brain Pool",
            "node_name": f"Big Brain Pool ({len(healthy_enabled)} nodes)",
            "link_type": "RPC Pool",
            "base_url": f"http://127.0.0.1:{int(cfg.get('pool_port', 8795))}",
            "model": requested_model,
            "temp_c": None,
            "ram_free_gb": round(sum(float(n.get("ram_free_gb") or 0) for n in healthy_enabled), 1),
        }

    # 2. Explicit Fast Offload mode
    if mode == "offload":
        ready = [n for n in healthy_enabled if n.get("llama_ready")] or healthy_enabled
        chosen = _pick_best_offload_node(ready, cfg.get("pinned_node_id", ""))
        if not chosen:
            return None
        if not chosen.get("llama_ready"):
            await remote_set_node_mode(chosen["id"], "offload")
        return {
            "mode": "offload",
            "strategy_label": "Fast Offload",
            "node_id": chosen["id"],
            "node_name": chosen["name"],
            "link_type": chosen.get("link_type", "LAN"),
            "base_url": f"http://{chosen['host']}:{chosen['port'] if chosen.get('peer_type') == 'Gemma Studio' else chosen['llama_port']}",
            "model": requested_model,
            "temp_c": chosen.get("temp_c"),
            "ram_free_gb": chosen.get("ram_free_gb"),
            "gpu": chosen.get("gpu"),
        }

    # 3. Smart Auto mode: single-node Fast Offload if it fits, else Big Brain Pool!
    needed_gb = estimate_model_ram_gb(requested_model, cfg.get("pool_model_path", ""))
    single_fit = [n for n in healthy_enabled if float(n.get("ram_free_gb") or 0) >= needed_gb]
    if single_fit:
        chosen = _pick_best_offload_node(single_fit, cfg.get("pinned_node_id", ""))
        if chosen:
            if not chosen.get("llama_ready"):
                await remote_set_node_mode(chosen["id"], "offload")
            return {
                "mode": "offload",
                "strategy_label": f"Smart Auto → Fast Offload (~{needed_gb} GB)",
                "node_id": chosen["id"],
                "node_name": chosen["name"],
                "link_type": chosen.get("link_type", "LAN"),
                "base_url": f"http://{chosen['host']}:{chosen['port'] if chosen.get('peer_type') == 'Gemma Studio' else chosen['llama_port']}",
                "model": requested_model,
                "temp_c": chosen.get("temp_c"),
                "ram_free_gb": chosen.get("ram_free_gb"),
                "gpu": chosen.get("gpu"),
            }

    pooled_gb = sum(float(n.get("ram_free_gb") or 0) for n in healthy_enabled)
    if pooled_gb >= needed_gb and cfg.get("pool_model_path"):
        if not is_rpc_pool_running():
            for n in healthy_enabled:
                if not n.get("rpc_ready"):
                    await remote_set_node_mode(n["id"], "pool")
            res = start_rpc_pool()
            if not res.get("ok"):
                return None
        return {
            "mode": "pool",
            "strategy_label": f"Smart Auto → Big Brain Pool (~{needed_gb} GB)",
            "node_name": f"Big Brain Pool ({len(healthy_enabled)} nodes)",
            "link_type": "RPC Pool",
            "base_url": f"http://127.0.0.1:{int(cfg.get('pool_port', 8795))}",
            "model": requested_model,
            "temp_c": None,
            "ram_free_gb": round(pooled_gb, 1),
        }

    return None


async def stream_mesh_chat(
    route: dict[str, Any],
    ollama_messages: list[dict[str, Any]],
    runtime_options: dict[str, Any] | None = None,
) -> AsyncIterator[dict[str, Any]]:
    opts = runtime_options or {}
    oai_msgs = [{"role": m.get("role", "user"), "content": m.get("content") or ""} for m in ollama_messages]
    body: dict[str, Any] = {
        "model": route.get("model") or "local",
        "messages": oai_msgs,
        "stream": True,
    }
    if "temperature" in opts:
        body["temperature"] = opts["temperature"]
    if "num_predict" in opts and isinstance(opts["num_predict"], int) and opts["num_predict"] > 0:
        body["max_tokens"] = opts["num_predict"]

    url = f"{route['base_url'].rstrip('/')}/v1/chat/completions"
    t0 = time.perf_counter()
    token_count = 0
    async with httpx.AsyncClient(timeout=180.0) as client:
        async with client.stream("POST", url, json=body) as resp:
            resp.raise_for_status()
            async for raw_line in resp.aiter_lines():
                line = raw_line.strip()
                if not line.startswith("data:"):
                    continue
                data_str = line[5:].strip()
                if data_str == "[DONE]":
                    break
                try:
                    ev = json.loads(data_str)
                except Exception:
                    continue
                choices = ev.get("choices") or []
                if not choices:
                    continue
                delta = choices[0].get("delta") or {}
                content = delta.get("content") or ""
                reasoning = delta.get("reasoning_content") or ""
                if content or reasoning:
                    token_count += 1
                    yield {"message": {"content": content, "thinking": reasoning}, "done": False}

    elapsed_ns = max(1, int((time.perf_counter() - t0) * 1e9))
    yield {
        "message": {"content": ""},
        "done": True,
        "eval_count": token_count,
        "eval_duration": elapsed_ns,
        "prompt_eval_count": 0,
    }


def build_pairing_kit_zip() -> bytes:
    cfg = _ensure_config()
    ips = _detect_host_ips()
    pair_json = json.dumps(
        {
            "host_lan_ip": ips.get("lan_ip", ""),
            "host_tailscale_ip": ips.get("tailscale_ip", ""),
            "pairing_token": cfg["pairing_token"],
            "max_temp_c": cfg["max_temp_c"],
            "min_battery_pct": cfg["min_battery_pct"],
            "agent_port": 8790,
            "llama_port": 8791,
            "rpc_port": 50052,
        },
        indent=2,
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("gemma-node/pair_config.json", pair_json)
        if MESH_NODE_DIR.exists():
            for fp in sorted(MESH_NODE_DIR.rglob("*")):
                if fp.is_file():
                    rel = fp.relative_to(MESH_NODE_DIR)
                    zf.write(fp, f"gemma-node/{rel.as_posix()}")
    return buf.getvalue()


async def benchmark_node(node_id: str) -> dict[str, Any]:
    """Run a 30-token speed benchmark (or agent RTT fallback) and persist tok/s for Smart Auto."""
    cfg = _ensure_config()
    node = next((n for n in _LAST_SCAN_NODES if n.get("id") == node_id), None)
    if not node or not node.get("online"):
        return {"ok": False, "error": "Node is offline. Click Scan USB / LAN first."}

    t0 = time.perf_counter()
    ttft_ms: int | None = None
    tok_count = 0
    method = "inference"

    if node.get("llama_ready"):
        target_port = int(node.get("port") or 8420) if node.get("peer_type") == "Gemma Studio" else int(node.get("llama_port") or 8791)
        peer_models = list(node.get("models") or [])
        if not peer_models:
            try:
                async with httpx.AsyncClient(timeout=5.0) as mclient:
                    mr = await mclient.get(f"http://{node['host']}:{target_port}/v1/models")
                    if mr.status_code == 200:
                        peer_models = [str(x.get("id")) for x in (mr.json().get("data") or []) if isinstance(x, dict) and x.get("id")]
            except Exception:
                pass
        chosen_model = peer_models[0] if peer_models else "gemma4:e4b"
        url = f"http://{node['host']}:{target_port}/v1/chat/completions"
        payload = {
            "model": chosen_model,
            "messages": [{"role": "user", "content": "Count from 1 to 20 separated by commas."}],
            "max_tokens": 32,
            "temperature": 0.1,
            "stream": True,
        }
        try:
            async with httpx.AsyncClient(timeout=45.0) as client:
                async with client.stream("POST", url, json=payload) as resp:
                    resp.raise_for_status()
                    ctype = (resp.headers.get("content-type") or "").lower()
                    if "text/event-stream" in ctype:
                        async for raw in resp.aiter_lines():
                            line = raw.strip()
                            if not line.startswith("data:") or line[5:].strip() == "[DONE]":
                                continue
                            if ttft_ms is None:
                                ttft_ms = int((time.perf_counter() - t0) * 1000)
                            tok_count += 1
                    else:
                        raw_body = await resp.aread()
                        j = json.loads(raw_body.decode("utf-8", "ignore"))
                        content = (((j.get("choices") or [{}])[0].get("message") or {}).get("content") or "")
                        if content:
                            ttft_ms = int((time.perf_counter() - t0) * 1000)
                            tok_count = max(1, len(content.split()))
        except Exception:
            tok_count = 0

    elapsed = max(0.001, time.perf_counter() - t0)
    if tok_count > 0:
        tok_s = round(tok_count / elapsed, 1)
    else:
        # Fallback: measure live RTT against /api/health (Studio) or /api/node/status (Node Agent)
        method = "link_ping"
        headers = {"X-Mesh-Token": cfg.get("pairing_token", "")} if cfg.get("pairing_token") else {}
        t_ping = time.perf_counter()
        ping_paths = ["/api/health", "/api/node/status"] if (node.get("peer_type") == "Gemma Studio" or int(node.get("port") or 0) == 8420) else ["/api/node/status", "/api/health"]
        ping_ok = False
        async with httpx.AsyncClient(timeout=6.0) as client:
            for pth in ping_paths:
                try:
                    r = await client.get(f"http://{node['host']}:{node['port']}{pth}", headers=headers)
                    if r.status_code == 200:
                        ping_ok = True
                        break
                except Exception:
                    continue
        if not ping_ok:
            return {"ok": False, "error": f"Could not reach {node['name']} at {node['host']}:{node['port']}"}
        ttft_ms = max(1, int((time.perf_counter() - t_ping) * 1000))
        tok_s = None

    benches = dict(cfg.get("node_benchmarks") or {})
    benches[node_id] = {"tok_s": tok_s, "ttft_ms": ttft_ms, "method": method, "ts": int(time.time())}
    cfg["node_benchmarks"] = benches
    _save_config(cfg)
    node["measured_tok_s"] = tok_s
    node["measured_ttft_ms"] = ttft_ms
    return {"ok": True, "node_id": node_id, "tok_s": tok_s, "ttft_ms": ttft_ms, "method": method}


async def push_model_to_node(node_id: str, local_model_path: str) -> dict[str, Any]:
    """Stream a local .gguf file directly from this host to a node's models/ folder."""
    cfg = _ensure_config()
    node = next((n for n in _LAST_SCAN_NODES if n.get("id") == node_id), None)
    if not node or not node.get("online"):
        return {"ok": False, "error": "Node is offline. Click Scan USB / LAN first."}
    src = Path(local_model_path or "").expanduser()
    if not src.exists() or not src.is_file():
        return {"ok": False, "error": f"Local file not found: {src}"}
    if src.suffix.lower() != ".gguf":
        return {"ok": False, "error": "Only .gguf model files can be pushed to a node."}

    size = src.stat().st_size
    headers = {
        "Content-Type": "application/octet-stream",
        "Content-Length": str(size),
        "X-Model-Filename": src.name,
    }
    if cfg.get("pairing_token"):
        headers["X-Mesh-Token"] = cfg["pairing_token"]

    async def _file_iter():
        with src.open("rb") as fh:
            while True:
                chunk = fh.read(1024 * 1024)
                if not chunk:
                    break
                yield chunk

    url = f"http://{node['host']}:{node['port']}/api/node/upload-model"
    t0 = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=600.0) as client:
            r = await client.post(url, headers=headers, content=_file_iter())
            res = r.json()
            if r.status_code == 200 and res.get("ok"):
                secs = max(0.01, time.perf_counter() - t0)
                mb_s = round((size / (1024 * 1024)) / secs, 1)
                node["models"] = res.get("models") or node.get("models") or []
                return {"ok": True, "filename": src.name, "bytes": size, "mb_per_sec": mb_s, "models": node["models"]}
            return {"ok": False, "error": res.get("error") or f"HTTP {r.status_code}"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def fetch_bench_live(node_id: str) -> dict[str, Any]:
    """Pull live hardware telemetry & spec sheet from a linked Gemma Bench v4 node."""
    import urllib.request as _ureq
    cfg = get_mesh_config()
    node = next((n for n in cfg.get("saved_nodes", []) if n.get("id") == node_id), None)
    if not node:
        return {"ok": False, "error": f"Node not found: {node_id}"}
    base = str(node.get("url") or "").rstrip("/") or f"http://{node.get('host', '127.0.0.1')}:{node.get('port', 8787)}"
    url = base + "/api/node/bench-live"
    token = str(node.get("token") or "")
    headers = {"X-Mesh-Token": token} if token else {}
    try:
        req = _ureq.Request(url, headers=headers)
        with _ureq.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
            return {"ok": True, "node_id": node_id, **data}
    except Exception as exc:
        return {"ok": False, "node_id": node_id, "error": str(exc)}


# === Gemma Suite v12.3.4: Zero-Config UDP LAN Beacon (48420) + ARP/Tailscale + Multi-Port Probe ===
DISCOVERY_UDP_PORT = 48420
DISCOVERY_MAGIC = b"GEMMA_DISCOVER_V11"
_BEACON_THREAD: Any = None
_BEACON_STOP = False


def _local_ip_set() -> set[str]:
    ips = {"127.0.0.1", "0.0.0.0", "::1"}
    try:
        for v in _detect_host_ips().values():
            if v:
                ips.add(str(v).strip())
    except Exception:
        pass
    if shutil.which("ip"):
        try:
            out = subprocess.check_output(["ip", "-4", "-o", "addr", "show"], text=True, timeout=1.5)
            for m in re.finditer(r"inet\s+(\d+\.\d+\.\d+\.\d+)/", out):
                ips.add(m.group(1))
        except Exception:
            pass
    return ips


def start_discovery_beacon(studio_port: int = 8420) -> None:
    """Run a lightweight UDP responder on port 48420 so any LAN peer clicking Scan finds this Studio instantly."""
    global _BEACON_THREAD, _BEACON_STOP
    if _BEACON_THREAD is not None and getattr(_BEACON_THREAD, "is_alive", lambda: False)():
        return
    _BEACON_STOP = False
    import sys as _sys
    import threading as _th

    def _serve() -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            if hasattr(socket, "SO_REUSEPORT"):
                try:
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
                except Exception:
                    pass
            sock.bind(("0.0.0.0", DISCOVERY_UDP_PORT))
            sock.settimeout(1.0)
        except Exception:
            try:
                sock.close()
            except Exception:
                pass
            return
        hostname = socket.gethostname()
        while not _BEACON_STOP:
            try:
                data, addr = sock.recvfrom(512)
                if data.startswith(DISCOVERY_MAGIC):
                    reply = json.dumps({
                        "type": "gemma-studio",
                        "name": hostname,
                        "port": studio_port,
                        "version": "12.3.4",
                        "os": _sys.platform,
                    }).encode("utf-8")
                    sock.sendto(reply, addr)
            except socket.timeout:
                continue
            except Exception:
                continue
        try:
            sock.close()
        except Exception:
            pass

    _BEACON_THREAD = _th.Thread(target=_serve, name="gemma-udp-beacon", daemon=True)
    _BEACON_THREAD.start()


def stop_discovery_beacon() -> None:
    global _BEACON_STOP
    _BEACON_STOP = True


def _discover_udp_beacon_candidates(timeout_s: float = 0.65) -> list[dict[str, Any]]:
    """Broadcast GEMMA_DISCOVER_V11 on UDP 48420 and collect instant replies from LAN peers."""
    local_ips = _local_ip_set()
    candidates: list[dict[str, Any]] = []
    seen: set[str] = set()
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.settimeout(0.2)
        sock.sendto(DISCOVERY_MAGIC, ("255.255.255.255", DISCOVERY_UDP_PORT))
        # Also send directed broadcast on local /24 subnets
        for ip in list(local_ips):
            parts = ip.split(".")
            if len(parts) == 4 and parts[0] in ("10", "172", "192"):
                try:
                    sock.sendto(DISCOVERY_MAGIC, (f"{parts[0]}.{parts[1]}.{parts[2]}.255", DISCOVERY_UDP_PORT))
                except Exception:
                    pass
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            try:
                raw, (rip, _rport) = sock.recvfrom(1024)
            except socket.timeout:
                continue
            except Exception:
                break
            if rip in local_ips:
                continue
            try:
                info = json.loads(raw.decode("utf-8", errors="ignore"))
            except Exception:
                continue
            port = int(info.get("port") or 8420)
            key = f"{rip}:{port}"
            if key in seen:
                continue
            seen.add(key)
            candidates.append({
                "id": f"lan:{key}",
                "name": info.get("name") or f"Gemma Studio ({rip})",
                "host": rip,
                "port": port,
                "link_type": "USB-C NCM" if rip.startswith("10.77.0.") else "LAN Wi-Fi",
                "source": "udp-beacon",
            })
    except Exception:
        pass
    finally:
        try:
            sock.close()
        except Exception:
            pass
    return candidates


def _discover_tailscale_candidates() -> list[dict[str, Any]]:
    if not shutil.which("tailscale"):
        return []
    local_ips = _local_ip_set()
    candidates: list[dict[str, Any]] = []
    try:
        out = subprocess.check_output(["tailscale", "status", "--json"], text=True, timeout=2.0, stderr=subprocess.DEVNULL)
        data = json.loads(out)
        peers = data.get("Peer") or {}
        for p in peers.values():
            if not p.get("Online"):
                continue
            ips = [x for x in (p.get("TailscaleIPs") or []) if ":" not in x and x not in local_ips]
            if not ips:
                continue
            ip = ips[0]
            name = (p.get("HostName") or p.get("DNSName") or ip).split(".")[0]
            candidates.append({
                "id": f"ts:{ip}:8420",
                "name": f"{name} (Tailscale)",
                "host": ip,
                "port": 8420,
                "link_type": "Tailscale",
                "source": "tailscale",
            })
    except Exception:
        pass
    return candidates


def _discover_arp_neighbor_candidates() -> list[dict[str, Any]]:
    """Read kernel ARP/neighbor table (instant, <20ms) to find live LAN peers even if UDP broadcast is filtered."""
    local_ips = _local_ip_set()
    candidates: list[dict[str, Any]] = []
    seen: set[str] = set()
    lines: list[str] = []
    try:
        if shutil.which("ip"):
            lines = subprocess.check_output(["ip", "-4", "neigh", "show"], text=True, timeout=1.2).splitlines()
        elif shutil.which("arp"):
            lines = subprocess.check_output(["arp", "-an"], text=True, timeout=1.2).splitlines()
    except Exception:
        return []
    for line in lines:
        if "FAILED" in line or "INCOMPLETE" in line:
            continue
        m = re.search(r"(\d+\.\d+\.\d+\.\d+)", line)
        if not m:
            continue
        ip = m.group(1)
        if ip in local_ips or ip in seen or ip.endswith(".1") or ip.endswith(".255"):
            continue
        seen.add(ip)
        candidates.append({
            "id": f"arp:{ip}:8420",
            "name": f"LAN Device ({ip})",
            "host": ip,
            "port": 8420,
            "link_type": "USB-C NCM" if ip.startswith("10.77.0.") else "LAN Wi-Fi",
            "source": "arp-neighbor",
        })
        if len(candidates) >= 24:
            break
    return candidates


async def test_host_connection(raw_host: str, explicit_port: int | None = None) -> dict[str, Any]:
    """Server-side multi-port probe (:8420 Studio -> :8421 Node -> :8790 legacy) with zero browser CORS issues."""
    clean = (raw_host or "").strip().replace("http://", "").replace("https://", "").split("/")[0]
    if not clean:
        return {"ok": False, "error": "Enter a host IP, hostname, or Tailscale IP first."}
    host = clean
    ports_to_try: list[int] = []
    if ":" in clean and not clean.startswith("["):
        h_part, p_part = clean.rsplit(":", 1)
        host = h_part.strip()
        if p_part.isdigit():
            ports_to_try.append(int(p_part))
    if explicit_port and explicit_port not in ports_to_try:
        ports_to_try.append(int(explicit_port))
    for dp in (8420, 8421, 8790):
        if dp not in ports_to_try:
            ports_to_try.append(dp)

    cfg = _ensure_config()
    for p in ports_to_try:
        res = await _probe_node({"id": f"test:{host}:{p}", "name": host, "host": host, "port": p, "source": "manual"}, cfg)
        if res.get("online"):
            return {
                "ok": True,
                "host": host,
                "port": res["port"],
                "name": res.get("name") or host,
                "latency_ms": res.get("latency_ms"),
                "peer_type": res.get("peer_type", "Gemma Studio" if res["port"] == 8420 else "Node Agent"),
                "message": f"Connected to {res.get('name') or host} on :{res['port']} ({res.get('latency_ms')} ms).",
            }
    return {
        "ok": False,
        "host": host,
        "error": (
            f"Could not reach {host} on ports 8420, 8421, or 8790. "
            "On the other PC, make sure Gemma Studio is running and allow TCP 8420 (Fedora/Bazzite: "
            "sudo firewall-cmd --add-port=8420/tcp --add-port=48420/udp --permanent && sudo firewall-cmd --reload)."
        ),
    }



def _detect_local_lan_ip_for(target_host: str) -> str:
    """Return the local interface IP that routes toward target_host (works over LAN, USB-C, and Tailscale)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(1.0)
        s.connect((target_host, 8420))
        ip = s.getsockname()[0]
        s.close()
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass
    return "127.0.0.1"


def accept_pair_handshake(
    peer_name: str,
    peer_host: str,
    peer_port: int = 8420,
    link_type: str = "LAN",
) -> dict[str, Any]:
    """Accept an incoming 2-way pair handshake from another Gemma Studio device and save it locally."""
    clean_host = (peer_host or "").strip()
    if not clean_host:
        raise ValueError("Missing peer host")
    clean_name = (peer_name or clean_host).strip()
    node = add_or_update_saved_node(clean_name, clean_host, int(peer_port or 8420), link_type or "LAN")
    # Stamp mutual_paired=True on saved node
    cfg = get_mesh_config()
    for n in cfg.get("saved_nodes", []):
        if n.get("host") == clean_host and int(n.get("port", 8420)) == int(peer_port or 8420):
            n["mutual_paired"] = True
            n["paired_at"] = time.time()
    _save_config(cfg)
    node["mutual_paired"] = True
    return {
        "ok": True,
        "paired": True,
        "mutual": True,
        "peer_name": socket.gethostname(),
        "port": int(os.environ.get("GEMMA_STUDIO_PORT", "8420") or 8420),
        "node": node,
    }


async def pair_with_peer(
    name: str,
    host: str,
    port: int = 8420,
    link_type: str = "LAN",
) -> dict[str, Any]:
    """Perform a verified 2-way pairing handshake with a remote Gemma Studio peer.

    Never falsely claims "Paired" if the remote device is unreachable, has its firewall
    closed, or fails to confirm the reciprocal handshake.
    """
    clean_host = (host or "").strip()
    if not clean_host:
        return {"ok": False, "mutual": False, "status": "invalid_host", "detail": "Host IP is required."}

    local_port = int(os.environ.get("GEMMA_STUDIO_PORT", "8420") or 8420)
    local_ip = _detect_local_lan_ip_for(clean_host)
    local_name = socket.gethostname()

    # Probe candidate ports (requested port first, then 8420 / 8421 / 8790)
    ports_to_try: list[int] = []
    for p in (int(port or 8420), 8420, 8421, 8790):
        if p not in ports_to_try:
            ports_to_try.append(p)

    confirmed_port: int | None = None
    peer_reply: dict[str, Any] = {}
    last_err = ""

    async with httpx.AsyncClient(timeout=6.0) as client:
        for p in ports_to_try:
            url = f"http://{clean_host}:{p}/api/mesh/pair-handshake"
            try:
                r = await client.post(
                    url,
                    json={
                        "name": local_name,
                        "host": local_ip,
                        "port": local_port,
                        "link_type": link_type or "LAN",
                    },
                )
                if r.status_code == 200:
                    data = r.json()
                    if data.get("ok") and data.get("paired"):
                        confirmed_port = p
                        peer_reply = data
                        break
                elif r.status_code == 404:
                    # Older Gemma Studio/node without pair-handshake endpoint: verify /api/health
                    last_err = f"Peer on {clean_host}:{p} is running an older version (update both devices to v12.3.4 for 2-way pairing)."
                else:
                    last_err = f"HTTP {r.status_code} from {clean_host}:{p}"
            except Exception as exc:
                if not last_err:
                    last_err = f"{clean_host}:{p} -> {exc}"

    if confirmed_port is None:
        return {
            "ok": False,
            "mutual": False,
            "status": "peer_unconfirmed",
            "detail": (
                f"Could not confirm 2-way pairing on {clean_host}:{port}. "
                f"Make sure Gemma Studio is open and LAN pairing firewall ports are unlocked on the other device. ({last_err})"
            ),
        }

    final_name = (peer_reply.get("peer_name") or name or clean_host).strip()
    node = add_or_update_saved_node(final_name, clean_host, confirmed_port, link_type or "LAN")
    cfg = get_mesh_config()
    for n in cfg.get("saved_nodes", []):
        if n.get("host") == clean_host and int(n.get("port", confirmed_port)) == confirmed_port:
            n["mutual_paired"] = True
            n["paired_at"] = time.time()
    _save_config(cfg)
    node["mutual_paired"] = True
    return {
        "ok": True,
        "mutual": True,
        "status": "paired_two_way",
        "message": f"Paired 2-way with {final_name} ({clean_host}:{confirmed_port})! Both devices are now linked.",
        "node": node,
    }
