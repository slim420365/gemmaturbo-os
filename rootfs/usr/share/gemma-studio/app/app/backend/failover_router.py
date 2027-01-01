"""Gemma Suite v12.3.4 — Seamless Workstation <-> Local Failover Router ("Zero Dead Air")."""
from __future__ import annotations

import time
from typing import Any

import httpx

from gemma_core.calibration import preflight_model_check
from gemma_core.models import is_allowed_gemma_model, pick_handheld_fallback

_LAST_FAILOVER: dict[str, Any] = {
    "failover_active": False,
    "reason": "",
    "active_model": "",
    "preferred_peer": "",
    "preferred_model": "",
    "updated_at": 0,
}


def get_failover_status() -> dict[str, Any]:
    return {"ok": True, **_LAST_FAILOVER}


async def resolve_chat_route(
    requested_model: str,
    peer_url: str = "",
    installed_local_models: list[str] | None = None,
    available_ram_gb: float | None = None,
) -> dict[str, Any]:
    global _LAST_FAILOVER
    if not is_allowed_gemma_model(requested_model):
        return {"ok": False, "error": "Only Gemma and Gemini models are permitted."}

    peer = (peer_url or "").strip().rstrip("/")
    peer_online = False
    if peer:
        if not peer.startswith(("http://", "https://")):
            peer = "http://" + peer
        try:
            async with httpx.AsyncClient(timeout=1.5) as client:
                r = await client.get(f"{peer}/api/health")
                peer_online = r.status_code == 200
        except Exception:
            peer_online = False

    if peer and peer_online:
        _LAST_FAILOVER = {
            "failover_active": False,
            "reason": "",
            "active_model": requested_model,
            "preferred_peer": peer,
            "preferred_model": requested_model,
            "updated_at": int(time.time()),
        }
        return {
            "ok": True,
            "target": "remote_workstation",
            "peer_url": peer,
            "model": requested_model,
            "failover_active": False,
            "badge": f"Workstation Mesh · {requested_model}",
        }

    # Peer offline or not configured -> run RAM pre-flight check for local execution
    pf = preflight_model_check(
        requested_model,
        available_ram_gb=available_ram_gb,
        has_online_mesh_peer=False,
        installed_models=installed_local_models,
    )
    local_model = pf.get("model") or pick_handheld_fallback(installed_local_models)
    failed_over = bool(peer and not peer_online) or (local_model != requested_model)
    badge = (
        f"Workstation offline -> local {local_model}"
        if (peer and not peer_online)
        else (f"RAM guard -> local {local_model}" if local_model != requested_model else f"Local · {local_model}")
    )

    _LAST_FAILOVER = {
        "failover_active": failed_over,
        "reason": pf.get("reason", ""),
        "active_model": local_model,
        "preferred_peer": peer,
        "preferred_model": requested_model,
        "updated_at": int(time.time()),
    }
    return {
        "ok": True,
        "target": "local",
        "peer_url": "",
        "model": local_model,
        "requested_model": requested_model,
        "failover_active": failed_over,
        "badge": badge,
        "preflight": pf,
    }
