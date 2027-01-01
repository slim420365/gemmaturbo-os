"""Gemma Studio v12.3.4 — Closet Node Ops: Wake-on-LAN, Thermal/Wattage Telemetry & Model-Size Fit Predictor."""
from __future__ import annotations

import json
import re
import socket
import urllib.request
from typing import Any


_MAC_RE = re.compile(r"^[0-9a-fA-F]{12}$")


def normalize_mac(mac: str) -> str:
    cleaned = re.sub(r"[^0-9a-fA-F]", "", str(mac or ""))
    if not _MAC_RE.match(cleaned):
        raise ValueError(f"Invalid MAC address: {mac!r}")
    return cleaned.lower()


def build_wol_packet(mac: str) -> bytes:
    """Build standard 102-byte Wake-on-LAN magic packet (6x 0xFF + 16x MAC)."""
    mac_hex = normalize_mac(mac)
    return b"\xff" * 6 + bytes.fromhex(mac_hex) * 16


def send_wol_magic_packet(mac: str, broadcast: str = "255.255.255.255", port: int = 9) -> dict[str, Any]:
    """Send a UDP Wake-on-LAN magic packet to wake a sleeping closet node."""
    pkt = build_wol_packet(mac)
    norm = normalize_mac(mac)
    fmt_mac = ":".join(norm[i:i+2] for i in range(0, 12, 2))
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.sendto(pkt, (str(broadcast or "255.255.255.255"), int(port or 9)))
    return {
        "ok": True,
        "mac": fmt_mac,
        "broadcast": broadcast,
        "port": int(port or 9),
        "packet_bytes": len(pkt),
    }


def estimate_node_watts(cpu_load_1m: float | None, profile: str = "balanced", has_gpu: bool = False) -> float:
    """Rough wattage estimate for a headless closet node based on load & thermal profile."""
    base = 42.0 if has_gpu else 18.0
    load_factor = min(max(float(cpu_load_1m or 0.3), 0.0), 8.0)
    mult = 0.8 if profile == "cool" else (1.2 if profile == "docked" else 1.0)
    return round((base + load_factor * (18.0 if has_gpu else 6.5)) * mult, 1)


def _auth_headers(base_headers: dict[str, str], token: str = "") -> dict[str, str]:
    hdrs = dict(base_headers)
    tok = str(token or "").strip()
    if tok:
        hdrs["Authorization"] = f"Bearer {tok}"
        hdrs["X-Gemma-Token"] = tok
    return hdrs


def poll_closet_node_telemetry(node_url: str, timeout: float = 2.0, token: str = "") -> dict[str, Any]:
    """Fetch live /api/node/thermals and return enriched temperature, fan, CPU & estimated wattage."""
    base = str(node_url or "").rstrip("/")
    if not base.startswith(("http://", "https://")):
        base = "http://" + base
    url = f"{base}/api/node/thermals"
    try:
        hdrs = _auth_headers({"User-Agent": "Gemma-Studio-Closet/10.5.2"}, token)
        req = urllib.request.Request(url, headers=hdrs)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        cpu = data.get("cpu") or {}
        prof = str(data.get("thermal_profile") or "balanced")
        watts = estimate_node_watts(cpu.get("load_1m"), profile=prof, has_gpu=False)
        return {
            "ok": True,
            "node_url": base,
            "online": True,
            "temp_c": data.get("temp_c"),
            "fans": data.get("fans") or [],
            "fan_count": int(data.get("fan_count") or 0),
            "cpu": cpu,
            "thermal_profile": prof,
            "policy": data.get("policy") or {},
            "est_watts": watts,
        }
    except Exception as exc:
        return {
            "ok": False,
            "node_url": base,
            "online": False,
            "error": str(exc)[:140],
            "temp_c": None,
            "fans": [],
            "est_watts": 0.0,
        }


def request_node_power_action(node_url: str, action: str = "poweroff", timeout: float = 3.0, token: str = "") -> dict[str, Any]:
    """Forward a poweroff/sleep/thermal action to a paired Gemma node agent."""
    base = str(node_url or "").rstrip("/")
    if not base.startswith(("http://", "https://")):
        base = "http://" + base
    act = str(action or "poweroff").lower().strip()
    if act in ("cool", "balanced", "docked"):
        endpoint = f"{base}/api/node/thermal"
        body = json.dumps({"profile": act, "apply_fan_pwm": True}).encode("utf-8")
    elif act == "poweroff":
        endpoint = f"{base}/api/node/poweroff"
        body = b"{}"
    else:
        return {"ok": False, "error": f"Unsupported action: {act}"}
    try:
        hdrs = _auth_headers({"Content-Type": "application/json", "User-Agent": "Gemma-Studio-Closet/10.5.2"}, token)
        req = urllib.request.Request(
            endpoint,
            data=body,
            headers=hdrs,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return {"ok": True, "node_url": base, "action": act, "response": json.loads(resp.read().decode("utf-8"))}
    except Exception as exc:
        return {"ok": False, "node_url": base, "action": act, "error": str(exc)[:160]}


def predict_model_fit(
    model_params_b: float,
    quant_bits: float = 4.0,
    context_k: float = 8.0,
    nodes: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Estimate whether the current mesh pool can fit a model, with per-node split & weakest-link warning."""
    params_b = max(0.1, float(model_params_b or 4.0))
    qbits = max(2.0, min(16.0, float(quant_bits or 4.0)))
    ctx_k = max(1.0, float(context_k or 8.0))

    # Weights (GB) + KV cache / runtime overhead (~12% + context allowance)
    weights_gb = params_b * (qbits / 8.0)
    kv_overhead_gb = max(0.8, weights_gb * 0.12 + (ctx_k * 0.08 * (params_b / 8.0)))
    required_gb = round(weights_gb + kv_overhead_gb, 2)

    pool = nodes or []
    total_gb = 0.0
    eligible_nodes: list[dict[str, Any]] = []
    slow_in_chain: list[str] = []
    for n in pool:
        mem = float(n.get("vram_gb") or 0.0) + float(n.get("ram_gb") or 0.0) * (0.0 if n.get("vram_gb") else 0.75)
        total_gb += mem
        if mem > 0:
            eligible_nodes.append({"name": str(n.get("name") or "node"), "usable_gb": round(mem, 2), "has_gpu": bool(n.get("has_gpu"))})
            if not n.get("has_gpu") and float(n.get("ram_gb") or 0.0) <= 8.5:
                slow_in_chain.append(str(n.get("name") or "node"))

    total_gb = round(total_gb, 2)
    headroom_gb = round(total_gb - required_gb, 2)
    ratio = (total_gb / required_gb) if required_gb > 0 else 0.0

    if not eligible_nodes:
        fit = "unknown"
        summary = f"Estimated footprint: {required_gb:.1f} GB ({weights_gb:.1f} GB weights + {kv_overhead_gb:.1f} GB KV/overhead). Provide node memory info to check fit."
    elif ratio >= 1.25:
        fit = "comfortable"
        summary = f"Fits comfortably ({total_gb:.1f} GB usable vs {required_gb:.1f} GB needed; +{headroom_gb:.1f} GB headroom)."
    elif ratio >= 1.0:
        fit = "tight"
        summary = f"Tight fit ({total_gb:.1f} GB usable vs {required_gb:.1f} GB needed). Consider lower context or Q4 quantization."
    else:
        fit = "no_fit"
        summary = f"Exceeds pool ({total_gb:.1f} GB usable vs {required_gb:.1f} GB needed; short by {abs(headroom_gb):.1f} GB). Add a node or pick a smaller quant/model."

    splits = []
    if eligible_nodes and total_gb > 0:
        for en in eligible_nodes:
            share = en["usable_gb"] / total_gb
            splits.append({
                "name": en["name"],
                "usable_gb": en["usable_gb"],
                "share_pct": round(share * 100.0, 1),
                "est_assigned_gb": round(required_gb * share, 2),
            })

    warning = None
    if slow_in_chain and fit in ("comfortable", "tight") and len(eligible_nodes) > 1:
        warning = f"Weakest-link warning: {', '.join(slow_in_chain)} may slow single-chat tokens/sec if placed in the main RPC chain."

    return {
        "ok": True,
        "model_params_b": params_b,
        "quant_bits": qbits,
        "context_k": ctx_k,
        "weights_gb": round(weights_gb, 2),
        "kv_overhead_gb": round(kv_overhead_gb, 2),
        "required_gb": required_gb,
        "pool_usable_gb": total_gb,
        "headroom_gb": headroom_gb,
        "fit": fit,
        "summary": summary,
        "warning": warning,
        "node_splits": splits,
    }
