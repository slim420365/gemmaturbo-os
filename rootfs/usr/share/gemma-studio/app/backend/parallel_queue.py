"""Gemma Studio v10.5.2 — Split-Job Parallel Queue & Cluster Topology Map Data."""
from __future__ import annotations

import threading
import time
import uuid
from typing import Any

from . import network_links as _nl


DEFAULT_JOB_TTL_S = 600.0
_LOCK = threading.Lock()
_JOBS: list[dict[str, Any]] = []
_BUSY_NODES: dict[str, str] = {}  # node_url -> job_id


def _reap_stale_jobs_locked(now: float | None = None) -> int:
    """Expire running jobs older than their TTL and release stuck nodes."""
    ts = now if now is not None else time.time()
    reaped = 0
    for j in _JOBS:
        if j.get("status") != "running":
            continue
        ttl = float(j.get("ttl_s") or DEFAULT_JOB_TTL_S)
        created = float(j.get("created_at") or ts)
        if ttl > 0 and (ts - created) >= ttl:
            j["status"] = "expired"
            j["completed_at"] = ts
            node = j.get("assigned_node")
            if node and _BUSY_NODES.get(node) == j.get("job_id"):
                _BUSY_NODES.pop(node, None)
            reaped += 1
    return reaped


def submit_job(
    task_type: str = "chat",
    label: str = "",
    nodes: list[dict[str, Any]] | None = None,
    ttl_s: float = DEFAULT_JOB_TTL_S,
) -> dict[str, Any]:
    """Assign a job to the best idle node matching task_type (background tasks prefer helper nodes)."""
    ttype = str(task_type or "chat").lower().strip()
    is_bg = ttype in ("rag_index", "embeddings", "summarize", "background")
    pool = nodes or []

    with _LOCK:
        _reap_stale_jobs_locked()
        # Pick idle node: prefer background_helper for bg jobs, primary_rpc for heavy jobs
        chosen: dict[str, Any] | None = None
        fallback_idle: dict[str, Any] | None = None
        for n in pool:
            n_url = str(n.get("url") or n.get("name") or "").strip()
            if not n_url or n_url in _BUSY_NODES:
                continue
            role = str(n.get("role") or "primary_rpc")
            if fallback_idle is None:
                fallback_idle = n
            if is_bg and role == "background_helper":
                chosen = n
                break
            if (not is_bg) and role == "primary_rpc":
                chosen = n
                break
        if chosen is None:
            chosen = fallback_idle

        job_id = uuid.uuid4().hex[:8]
        assigned_url = str(chosen.get("url") or chosen.get("name") or "") if chosen else None
        status = "running" if assigned_url else "queued"
        if assigned_url:
            _BUSY_NODES[assigned_url] = job_id

        job = {
            "job_id": job_id,
            "task_type": ttype,
            "label": str(label or f"{ttype}-{job_id}"),
            "status": status,
            "assigned_node": assigned_url,
            "ttl_s": max(5.0, float(ttl_s or DEFAULT_JOB_TTL_S)),
            "created_at": time.time(),
        }
        _JOBS.append(job)
        # Keep history bounded
        if len(_JOBS) > 100:
            del _JOBS[:-100]
        return {"ok": True, "job": job}


def complete_job(job_id: str) -> dict[str, Any]:
    jid = str(job_id or "").strip()
    with _LOCK:
        target = next((j for j in _JOBS if j["job_id"] == jid), None)
        if not target:
            return {"ok": False, "error": f"Job not found: {jid}"}
        target["status"] = "completed"
        target["completed_at"] = time.time()
        node = target.get("assigned_node")
        if node and _BUSY_NODES.get(node) == jid:
            _BUSY_NODES.pop(node, None)
        return {"ok": True, "job": target}


def get_queue_status() -> dict[str, Any]:
    with _LOCK:
        reaped = _reap_stale_jobs_locked()
        running = sum(1 for j in _JOBS if j["status"] == "running")
        queued = sum(1 for j in _JOBS if j["status"] == "queued")
        completed = sum(1 for j in _JOBS if j["status"] == "completed")
        expired = sum(1 for j in _JOBS if j["status"] == "expired")
        return {
            "ok": True,
            "default_ttl_s": DEFAULT_JOB_TTL_S,
            "reaped_now": reaped,
            "counts": {"running": running, "queued": queued, "completed": completed, "expired": expired, "total": len(_JOBS)},
            "busy_nodes": dict(_BUSY_NODES),
            "jobs": list(reversed(_JOBS[-20:])),
        }


def clear_queue() -> dict[str, Any]:
    with _LOCK:
        _JOBS.clear()
        _BUSY_NODES.clear()
        return {"ok": True, "cleared": True}


def build_topology_map(
    host_label: str = "Primary Host (:8420)",
    nodes: list[dict[str, Any]] | None = None,
    probe: bool = False,
) -> dict[str, Any]:
    """Build structured hub-and-spoke topology data with transport classification & latency."""
    pool = nodes or []
    edges: list[dict[str, Any]] = []
    for n in pool:
        url = str(n.get("url") or "").strip()
        name = str(n.get("name") or url or "node")
        ltype = _nl.classify_link(url) if url else str(n.get("link_type") or "lan")
        prio = _nl.LINK_PRIORITY.get(ltype, 50)
        reachable = n.get("reachable")
        latency_ms = n.get("latency_ms")
        if probe and url:
            reachable, latency_ms = _nl._probe_tcp(url, timeout=0.5)
        role = str(n.get("role") or _nl.recommend_node_role(
            cpu_cores=int(n.get("cpu_cores") or 0),
            ram_gb=float(n.get("ram_gb") or 0.0),
            has_gpu=bool(n.get("has_gpu", False)),
            link_type=ltype,
            latency_ms=latency_ms,
        )["role"])
        edges.append({
            "name": name,
            "url": url,
            "link_type": ltype,
            "priority": prio,
            "role": role,
            "reachable": reachable,
            "latency_ms": latency_ms,
        })
    return {
        "ok": True,
        "version": "10.5.2",
        "hub": {"name": host_label, "role": "primary_host", "port": 8420},
        "nodes": edges,
        "node_count": len(edges),
    }
