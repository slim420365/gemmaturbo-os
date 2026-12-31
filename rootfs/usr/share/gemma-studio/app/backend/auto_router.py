"""Gemma Studio v8.7.0 — Auto-Pick Best Mode Router.

Chooses the best execution mode automatically using live 3-sample median RTT
and RPC port availability:
  1. pool    — 1+ enabled nodes with RTT < 3.0 ms AND RPC :50052 open
  2. offload — 1+ enabled online nodes (picks lowest RTT)
  3. local   — graceful local fallback when no peers are online
"""
from __future__ import annotations

from typing import Any

from . import cluster_pairing, ecosystem_config, swarm_router


def decide_route(preferred_mode: str = "auto", prompt: str = "") -> dict[str, Any]:
    cfg = ecosystem_config.load_cluster()
    if preferred_mode == "swarm":
        st = cluster_pairing.get_cluster_status()
        peers = [p for p in (st.get("peers") or []) if p.get("enabled", True) and p.get("online")]
        return swarm_router.build_plan(prompt, nodes=peers, preferred_mode="swarm")
    if preferred_mode in ("local", "offload", "pool"):
        return {"ok": True, "mode": preferred_mode, "reason": f"User forced {preferred_mode} mode."}
    if not cfg.get("auto_route_enabled", True):
        return {"ok": True, "mode": "local", "reason": "Auto-routing disabled in cluster.json."}

    st = cluster_pairing.get_cluster_status()
    peers = [p for p in (st.get("peers") or []) if p.get("enabled", True) and p.get("online")]
    if not peers:
        return {"ok": True, "mode": "local", "reason": "No paired peers online; running locally.", "target_node": None, "rpc_arg": ""}

    pool_ready = sorted(
        [p for p in peers if p.get("recommendation") == "rpc_pool_ready" and p.get("rpc_port_open")],
        key=lambda x: float(x.get("rtt_ms") or 999.0),
    )
    if pool_ready:
        rpc_arg = ",".join(str(p["rpc_endpoint"]) for p in pool_ready)
        return {
            "ok": True,
            "mode": "pool",
            "reason": f"{len(pool_ready)} fast node(s) (< 3 ms, :50052 open) ready for RPC tensor pooling.",
            "target_node": pool_ready[0]["name"],
            "rtt_ms": pool_ready[0]["rtt_ms"],
            "rpc_arg": rpc_arg,
            "pool_nodes": [p["name"] for p in pool_ready],
        }

    use_sw, sw_reason = swarm_router.should_use_swarm(prompt, preferred_mode=preferred_mode, online_count=len(peers))
    if use_sw:
        return swarm_router.build_plan(prompt, nodes=peers, preferred_mode="swarm")
    fastest = min(peers, key=lambda x: float(x.get("rtt_ms") or 999.0))
    return {
        "ok": True,
        "mode": "offload",
        "reason": f"Fastest online peer is {fastest['name']} ({fastest['rtt_ms']} ms); offloading full turn.",
        "target_node": fastest["name"],
        "target_host": fastest["host"],
        "rtt_ms": fastest["rtt_ms"],
        "rpc_arg": "",
    }
