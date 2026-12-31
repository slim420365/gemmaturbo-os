"""Gemma Suite v10.5.2 — Android Companion App Readiness API.

Provides:
  1. Direct LAN contract discovery (/api/companion/contract)
  2. 1-tap QR pairing payload + SVG (/api/companion/qr-payload)
  3. Intermittent Wi-Fi ping & offline queue (/api/companion/ping, /api/companion/queue)
  4. Form-factor layout presets for phone, tablet & gaming handheld (/api/companion/layout)
  5. Battery-safe power policy defaulting mobile devices to client mode (/api/companion/power-policy)
"""
from __future__ import annotations

import json
import os
import socket
import time
import uuid
from typing import Any

from . import db

QUEUE_PATH = db.DATA_DIR / "companion_offline_queue.json"
POWER_PATH = db.DATA_DIR / "companion_power_policy.json"

SUITE_VERSION = "10.5.2"
DEFAULT_PORT = 8420
LEGACY_PORT_FALLBACK = 8788
NODE_AGENT_PORT = 8790
RPC_SERVER_PORT = 50052
MDNS_SERVICE = "_gemma-node._tcp"


def get_studio_port(override: int | None = None) -> int:
    """Resolve the live Gemma Studio HTTP port (override -> GEMMA_STUDIO_PORT -> 8420)."""
    for candidate in (override, os.environ.get("GEMMA_STUDIO_PORT"), DEFAULT_PORT):
        if candidate in (None, "", 0):
            continue
        try:
            p = int(candidate)
            if 1 <= p <= 65535:
                return p
        except (TypeError, ValueError):
            continue
    return DEFAULT_PORT


def get_probe_order(port: int | None = None) -> list[int]:
    """Return deduplicated Android client port probe order (live port first, legacy 8788 fallback)."""
    live = get_studio_port(port)
    order = [live]
    if LEGACY_PORT_FALLBACK != live:
        order.append(LEGACY_PORT_FALLBACK)
    return order

LAYOUT_PRESETS: dict[str, dict[str, Any]] = {
    "phone": {
        "form_factor": "phone",
        "navigation": "bottom_bar",
        "split_pane": False,
        "show_cluster_sidebar": False,
        "keyboard_override_chips": ["Auto", "Local", "Hybrid", "Gemini", "Swarm"],
        "dpad_focus_mode": False,
        "min_touch_target_dp": 48,
    },
    "tablet": {
        "form_factor": "tablet",
        "navigation": "rail",
        "split_pane": True,
        "show_cluster_sidebar": True,
        "keyboard_override_chips": ["Auto", "Local", "Hybrid", "Gemini", "Swarm"],
        "dpad_focus_mode": False,
        "min_touch_target_dp": 48,
    },
    "handheld": {
        "form_factor": "handheld",
        "navigation": "compact_top",
        "split_pane": False,
        "show_cluster_sidebar": False,
        "keyboard_override_chips": ["Auto", "Local", "Hybrid", "Gemini", "Swarm"],
        "dpad_focus_mode": True,
        "controller_shortcuts": {"LB": "prev_mode", "RB": "next_mode", "START": "send", "SELECT": "toggle_pro"},
        "min_touch_target_dp": 52,
    },
}

DEFAULT_POWER_POLICY: dict[str, Any] = {
    "default_role": "client",
    "worker_opt_in": False,
    "require_charging_for_worker": True,
    "min_battery_pct": 30,
    "wifi_only_sync": True,
}


def _detect_lan_ip() -> str:
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("10.255.255.255", 1))
        ip = sock.getsockname()[0]
        sock.close()
        return ip
    except Exception:
        return "127.0.0.1"


def get_contract(host: str | None = None, port: int | None = None) -> dict[str, Any]:
    ip = host or _detect_lan_ip()
    resolved_port = get_studio_port(port)
    base = f"http://{ip}:{resolved_port}"
    return {
        "ok": True,
        "suite_version": SUITE_VERSION,
        "bench_version": "4.3.4",
        "gemmaturbo_os_version": "2.7.0",
        "node_overlay_version": SUITE_VERSION,
        "base_url": base,
        "mdns_service": MDNS_SERVICE,
        "ports": {
            "studio": resolved_port,
            "legacy_studio_fallback": LEGACY_PORT_FALLBACK,
            "probe_order": get_probe_order(resolved_port),
            "node_agent": NODE_AGENT_PORT,
            "rpc_server": RPC_SERVER_PORT,
        },
        "auth_headers": ["Authorization: Bearer <token>", "X-Gemma-Token: <token>"],
        "endpoints": {
            "ping": "/api/companion/ping",
            "contract": "/api/companion/contract",
            "design_tokens": "/static/design-tokens.json",
            "universal_themes_css": "/static/universal_themes.css",
            "qr_payload": "/api/companion/qr-payload",
            "layout": "/api/companion/layout",
            "power_policy": "/api/companion/power-policy",
            "offline_queue": "/api/companion/queue",
            "compute_balance": "/api/compute-balance",
            "compute_balance_route": "/api/compute-balance/route",
            "swarm_config": "/api/swarm/config",
            "swarm_plan": "/api/swarm/plan",
            "swarm_run": "/api/swarm/run",
            "egpu_detect": "/api/egpu/detect",
            "openai_chat": "/v1/chat/completions",
            "openai_models": "/v1/models",
            "token_metrics": "/api/tokens/metrics",
            "token_optimize": "/api/tokens/optimize",
            "workload_dispersal": "/api/workload/dispersal",
        },
        "override_chips": ["Auto", "Local", "Hybrid", "Gemini", "Swarm"],
        "client_mode_default": True,
    }


def get_qr_payload(token: str = "", host: str | None = None, port: int | None = None) -> dict[str, Any]:
    ip = host or _detect_lan_ip()
    resolved_port = get_studio_port(port)
    pair_uri = f"gemma://pair?h={ip}:{resolved_port}&p={token or ''}"
    payload = {
        "type": "gemma_companion_pair",
        "v": SUITE_VERSION,
        "host": ip,
        "port": resolved_port,
        "legacy_port_fallback": LEGACY_PORT_FALLBACK,
        "probe_order": get_probe_order(resolved_port),
        "mdns_service": MDNS_SERVICE,
        "pair_uri": pair_uri,
        "base_url": f"http://{ip}:{resolved_port}",
        "token": token or "",
        "role_default": "client",
        "worker_opt_in": False,
    }
    raw_json = json.dumps(payload, separators=(",", ":"))
    svg = ""
    try:
        from . import qr_svg
        if hasattr(qr_svg, "render_qr_svg"):
            svg = qr_svg.render_qr_svg(raw_json)
    except Exception:
        svg = ""
    return {
        "ok": True,
        "payload": payload,
        "payload_json": raw_json,
        "qr_svg_available": bool(svg),
        "qr_svg": svg,
    }


def get_layout_preset(form_factor: str = "phone") -> dict[str, Any]:
    ff = (form_factor or "phone").strip().lower()
    if ff not in LAYOUT_PRESETS:
        ff = "phone"
    return {"ok": True, **LAYOUT_PRESETS[ff]}


def get_power_policy() -> dict[str, Any]:
    policy = dict(DEFAULT_POWER_POLICY)
    if POWER_PATH.exists():
        try:
            raw = json.loads(POWER_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                policy["default_role"] = "worker" if raw.get("default_role") == "worker" else "client"
                policy["worker_opt_in"] = bool(raw.get("worker_opt_in", False))
                policy["require_charging_for_worker"] = bool(raw.get("require_charging_for_worker", True))
                policy["min_battery_pct"] = max(10, min(90, int(raw.get("min_battery_pct") or 30)))
                policy["wifi_only_sync"] = bool(raw.get("wifi_only_sync", True))
        except Exception:
            pass
    return {"ok": True, **policy}


def save_power_policy(updates: dict[str, Any]) -> dict[str, Any]:
    cur = get_power_policy()
    cur.pop("ok", None)
    if "default_role" in updates:
        cur["default_role"] = "worker" if str(updates["default_role"]).lower() == "worker" else "client"
    if "worker_opt_in" in updates:
        cur["worker_opt_in"] = bool(updates["worker_opt_in"])
    if "require_charging_for_worker" in updates:
        cur["require_charging_for_worker"] = bool(updates["require_charging_for_worker"])
    if "min_battery_pct" in updates and updates["min_battery_pct"] is not None:
        cur["min_battery_pct"] = max(10, min(90, int(updates["min_battery_pct"])))
    if "wifi_only_sync" in updates:
        cur["wifi_only_sync"] = bool(updates["wifi_only_sync"])
    db.DATA_DIR.mkdir(parents=True, exist_ok=True)
    POWER_PATH.write_text(json.dumps(cur, indent=2), encoding="utf-8")
    return get_power_policy()


def ping() -> dict[str, Any]:
    return {
        "ok": True,
        "suite_version": SUITE_VERSION,
        "ts": round(time.time(), 3),
        "queue_depth": len(list_offline_queue()["items"]),
    }


def list_offline_queue() -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    if QUEUE_PATH.exists():
        try:
            raw = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                now = time.time()
                items = [x for x in raw if isinstance(x, dict) and float(x.get("expires_at") or (now + 1)) > now]
        except Exception:
            items = []
    return {"ok": True, "count": len(items), "items": items}


def enqueue_offline_turn(payload: dict[str, Any]) -> dict[str, Any]:
    items = list_offline_queue()["items"]
    now = time.time()
    ttl_s = max(60, min(86400, int(payload.get("ttl_s") or 3600)))
    entry = {
        "id": str(payload.get("id") or f"q-{uuid.uuid4().hex[:8]}"),
        "prompt": str(payload.get("prompt") or "").strip(),
        "override": str(payload.get("override") or "default").strip().lower(),
        "form_factor": str(payload.get("form_factor") or "phone").strip().lower(),
        "created_at": round(now, 3),
        "expires_at": round(now + ttl_s, 3),
        "status": "queued",
    }
    if not entry["prompt"]:
        return {"ok": False, "error": "prompt is required"}
    items.append(entry)
    db.DATA_DIR.mkdir(parents=True, exist_ok=True)
    QUEUE_PATH.write_text(json.dumps(items, indent=2), encoding="utf-8")
    return {"ok": True, "queued": entry, "count": len(items)}
