"""Gemma Suite v10.5.2 — Live Workload Dispersal & Node/Model Attribution Tracker.

Tracks exactly which node and which model worked on what task, across:
  local | offload | pool | swarm | gemini
Provides per-node share %, per-model share %, specialty breakdown, and recent job ledger.
"""
from __future__ import annotations

import json
import time
import uuid
from typing import Any

from . import db

LEDGER_PATH = db.DATA_DIR / "workload_ledger.json"
MAX_LEDGER_ENTRIES = 120


def _load_entries() -> list[dict[str, Any]]:
    if not LEDGER_PATH.exists():
        return []
    try:
        raw = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
        return raw if isinstance(raw, list) else []
    except Exception:
        return []


def record_workload(
    *,
    node: str,
    model: str,
    task_label: str,
    mode: str = "swarm",
    specialty: str = "general",
    input_tokens: int = 0,
    output_tokens: int = 0,
    cached_tokens: int = 0,
    latency_ms: float = 0.0,
    status: str = "ok",
    request_id: str | None = None,
) -> dict[str, Any]:
    entries = _load_entries()
    item = {
        "request_id": request_id or f"w-{uuid.uuid4().hex[:8]}",
        "timestamp": round(time.time(), 3),
        "mode": str(mode or "local"),
        "task_label": str(task_label or "prompt")[:140],
        "node": str(node or "local-master"),
        "model": str(model or "local-default"),
        "specialty": str(specialty or "general"),
        "input_tokens": max(0, int(input_tokens)),
        "output_tokens": max(0, int(output_tokens)),
        "total_tokens": max(0, int(input_tokens)) + max(0, int(output_tokens)),
        "cached_tokens": max(0, int(cached_tokens)),
        "latency_ms": round(float(latency_ms or 0.0), 1),
        "status": str(status or "ok"),
    }
    entries.append(item)
    if len(entries) > MAX_LEDGER_ENTRIES:
        entries = entries[-MAX_LEDGER_ENTRIES:]
    db.DATA_DIR.mkdir(parents=True, exist_ok=True)
    LEDGER_PATH.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    return {"ok": True, "recorded": item}


def get_dispersal_summary(recent_limit: int = 25) -> dict[str, Any]:
    entries = _load_entries()
    total_tasks = len(entries)
    total_tokens = sum(int(e.get("total_tokens") or 0) for e in entries) or 0

    by_node: dict[str, dict[str, Any]] = {}
    by_model: dict[str, dict[str, Any]] = {}
    by_mode: dict[str, int] = {}

    for e in entries:
        n = str(e.get("node") or "unknown")
        m = str(e.get("model") or "unknown")
        md = str(e.get("mode") or "local")
        tok = int(e.get("total_tokens") or 0)
        lat = float(e.get("latency_ms") or 0.0)
        spec = str(e.get("specialty") or "general")

        by_mode[md] = by_mode.get(md, 0) + 1

        nb = by_node.setdefault(n, {"node": n, "tasks": 0, "tokens": 0, "latency_sum": 0.0, "models": set(), "specialties": set()})
        nb["tasks"] += 1
        nb["tokens"] += tok
        nb["latency_sum"] += lat
        nb["models"].add(m)
        nb["specialties"].add(spec)

        mb = by_model.setdefault(m, {"model": m, "tasks": 0, "tokens": 0, "nodes": set(), "specialties": set()})
        mb["tasks"] += 1
        mb["tokens"] += tok
        mb["nodes"].add(n)
        mb["specialties"].add(spec)

    nodes_out = []
    for nb in by_node.values():
        share = round((nb["tokens"] / total_tokens) * 100.0, 1) if total_tokens else round((nb["tasks"] / max(1, total_tasks)) * 100.0, 1)
        nodes_out.append({
            "node": nb["node"],
            "tasks": nb["tasks"],
            "tokens": nb["tokens"],
            "share_pct": share,
            "avg_latency_ms": round(nb["latency_sum"] / max(1, nb["tasks"]), 1),
            "models": sorted(nb["models"]),
            "specialties": sorted(nb["specialties"]),
        })
    nodes_out.sort(key=lambda x: (-x["share_pct"], -x["tasks"]))

    models_out = []
    for mb in by_model.values():
        share = round((mb["tokens"] / total_tokens) * 100.0, 1) if total_tokens else round((mb["tasks"] / max(1, total_tasks)) * 100.0, 1)
        models_out.append({
            "model": mb["model"],
            "tasks": mb["tasks"],
            "tokens": mb["tokens"],
            "share_pct": share,
            "nodes": sorted(mb["nodes"]),
            "specialties": sorted(mb["specialties"]),
        })
    models_out.sort(key=lambda x: (-x["share_pct"], -x["tasks"]))

    return {
        "ok": True,
        "total_tasks": total_tasks,
        "total_tokens": total_tokens,
        "by_mode": by_mode,
        "nodes": nodes_out,
        "models": models_out,
        "recent": list(reversed(entries[-max(1, min(100, recent_limit)):])),
    }
