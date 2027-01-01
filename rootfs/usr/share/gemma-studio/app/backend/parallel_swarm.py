"""Gemma Suite v12.3.4 — True Parallel Compute Mesh & Multi-Node Builder Swarming."""
from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx

from gemma_core.models import is_allowed_gemma_model
from . import compute_mesh

_SWARM_STATE: dict[str, Any] = {"active_jobs": 0, "last_run": None}


def get_swarm_status() -> dict[str, Any]:
    cfg = compute_mesh.get_mesh_config()
    nodes = cfg.get("saved_nodes", []) if isinstance(cfg, dict) else []
    return {
        "ok": True,
        "active_jobs": _SWARM_STATE["active_jobs"],
        "configured_nodes": len(nodes),
        "last_run": _SWARM_STATE["last_run"],
    }


async def _run_subtask(task: dict[str, Any], worker_url: str, model: str, dry_run: bool = False) -> dict[str, Any]:
    t0 = time.perf_counter()
    tid = str(task.get("id") or "task")
    prompt = str(task.get("prompt") or "")
    role = str(task.get("role") or "draft")
    if not is_allowed_gemma_model(model):
        return {"id": tid, "ok": False, "error": f"Non-Gemma model rejected: {model}"}

    if dry_run:
        return {
            "id": tid,
            "role": role,
            "worker": worker_url,
            "model": model,
            "ok": True,
            "dry_run": True,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
        }

    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            r = await client.post(
                f"{worker_url.rstrip('/')}/v1/chat/completions",
                json={"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False},
            )
            if r.status_code < 400:
                data = r.json()
                text = (((data.get("choices") or [{}])[0].get("message") or {}).get("content")) or ""
                return {
                    "id": tid,
                    "role": role,
                    "worker": worker_url,
                    "model": model,
                    "ok": True,
                    "output": text,
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
                }
            return {"id": tid, "role": role, "worker": worker_url, "model": model, "ok": False, "status": r.status_code}
    except Exception as exc:
        return {"id": tid, "role": role, "worker": worker_url, "model": model, "ok": False, "error": str(exc)}


async def dispatch_parallel_swarm(
    tasks: list[dict[str, Any]],
    primary_model: str = "gemma4:e4b",
    accelerator_model: str = "gemma4:e2b",
    dry_run: bool = False,
) -> dict[str, Any]:
    if not is_allowed_gemma_model(primary_model) or not is_allowed_gemma_model(accelerator_model):
        return {"ok": False, "error": "Only Gemma and Gemini models are permitted in Parallel Swarm."}

    cfg = compute_mesh.get_mesh_config()
    saved = [n for n in (cfg.get("saved_nodes", []) if isinstance(cfg, dict) else []) if n.get("enabled", True)]
    acc_urls = []
    for n in saved:
        u = str(n.get("url") or n.get("host") or "").strip()
        if u:
            acc_urls.append(u if u.startswith(("http://", "https://")) else f"http://{u}:8420")

    local_url = "http://127.0.0.1:8420"
    _SWARM_STATE["active_jobs"] += 1
    t_start = time.perf_counter()
    try:
        coros = []
        acc_idx = 0
        for t in tasks:
            role = str(t.get("role") or "draft").lower()
            # Route heavy code/architecture to primary workstation; distribute draft/verify/lint to accelerators
            if role in ("draft", "verify", "lint", "summary") and acc_urls:
                w_url = acc_urls[acc_idx % len(acc_urls)]
                acc_idx += 1
                coros.append(_run_subtask(t, w_url, accelerator_model, dry_run=dry_run))
            else:
                coros.append(_run_subtask(t, local_url, primary_model, dry_run=dry_run))
        results = await asyncio.gather(*coros)
    finally:
        _SWARM_STATE["active_jobs"] = max(0, _SWARM_STATE["active_jobs"] - 1)

    summary = {
        "ok": True,
        "task_count": len(results),
        "succeeded": sum(1 for r in results if r.get("ok")),
        "accelerator_nodes_used": len(acc_urls),
        "total_elapsed_ms": round((time.perf_counter() - t_start) * 1000, 1),
        "results": results,
    }
    _SWARM_STATE["last_run"] = {"task_count": len(results), "succeeded": summary["succeeded"], "timestamp": int(time.time())}
    return summary
