"""Gemma Suite v12.3.4 — Mobile Companion Bridge (Delta Sync, Push-to-Mesh Jobs & Adaptive Profile)."""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any

from gemma_core.keyring import build_station_payload
from gemma_core.models import is_allowed_gemma_model
from gemma_core.remote_access import get_remote_access_config
from gemma_core.ui_mirror import get_ui_mirror

JOBS_PATH = Path.home() / ".config/gemma-suite/mobile-jobs.json"
ALLOWED_JOB_TYPES = ("chat", "builder", "swarm", "bench_summary")


def resolve_mobile_profile(headers: dict[str, str] | Any) -> dict[str, Any]:
    """Inspect X-Gemma-Client and X-Gemma-Network headers to return adaptive token/image/stream limits."""
    client = str(headers.get("x-gemma-client") or "").strip().lower()
    net = str(headers.get("x-gemma-network") or "wifi").strip().lower()
    is_mobile = "android" in client or "ios" in client or "mobile" in client
    is_cellular = net in ("cellular", "5g", "lte", "4g", "metered")

    if is_mobile and is_cellular:
        return {
            "profile": "compact-cellular",
            "is_mobile": True,
            "is_cellular": True,
            "max_image_px": 1024,
            "recommended_context": 8192,
            "sse_compact": True,
        }
    if is_mobile:
        return {
            "profile": "standard-mobile-wifi",
            "is_mobile": True,
            "is_cellular": False,
            "max_image_px": 1600,
            "recommended_context": 16384,
            "sse_compact": True,
        }
    return {
        "profile": "desktop-full",
        "is_mobile": False,
        "is_cellular": False,
        "max_image_px": 2560,
        "recommended_context": 32768,
        "sse_compact": False,
    }


def _load_jobs(path: Path | None = None) -> dict[str, Any]:
    p = path or JOBS_PATH
    if p.is_file():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("jobs"), dict):
                return data
        except Exception:
            pass
    return {"schema_version": "1.0", "jobs": {}}


def _save_jobs(data: dict[str, Any], path: Path | None = None) -> None:
    p = path or JOBS_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def submit_mobile_job(
    prompt: str,
    job_type: str = "builder",
    model: str = "gemma4:e4b",
    device_id: str = "android-companion",
    metadata: dict[str, Any] | None = None,
    path: Path | None = None,
) -> dict[str, Any]:
    text = (prompt or "").strip()
    if not text:
        return {"ok": False, "error": "prompt is required."}
    if not is_allowed_gemma_model(model):
        return {"ok": False, "error": "Only Gemma and Gemini models are permitted."}
    jtype = (job_type or "builder").strip().lower()
    if jtype not in ALLOWED_JOB_TYPES:
        jtype = "builder"

    now = int(time.time())
    jid = f"mjob-{uuid.uuid4().hex[:10]}"
    job = {
        "job_id": jid,
        "job_type": jtype,
        "model": model,
        "device_id": (device_id or "android-companion").strip(),
        "prompt": text,
        "metadata": metadata or {},
        "status": "queued",
        "result": None,
        "created_at": now,
        "updated_at": now,
    }
    data = _load_jobs(path)
    data["jobs"][jid] = job
    _save_jobs(data, path)
    return {"ok": True, "job": job}


def list_mobile_jobs(limit: int = 30, path: Path | None = None) -> dict[str, Any]:
    data = _load_jobs(path)
    items = sorted(data["jobs"].values(), key=lambda x: int(x.get("updated_at") or 0), reverse=True)[: max(1, min(100, limit))]
    return {"ok": True, "count": len(items), "jobs": items}


def get_mobile_job(job_id: str, path: Path | None = None) -> dict[str, Any]:
    data = _load_jobs(path)
    job = data["jobs"].get((job_id or "").strip())
    if not job:
        return {"ok": False, "error": f"Job '{job_id}' not found."}
    return {"ok": True, "job": job}


def cancel_mobile_job(job_id: str, path: Path | None = None) -> dict[str, Any]:
    data = _load_jobs(path)
    jid = (job_id or "").strip()
    job = data["jobs"].get(jid)
    if not job:
        return {"ok": False, "error": f"Job '{job_id}' not found."}
    job["status"] = "cancelled"
    job["updated_at"] = int(time.time())
    _save_jobs(data, path)
    return {"ok": True, "job": job}


def build_mobile_sync_payload(
    since_ts: int = 0,
    headers: dict[str, str] | Any = None,
    session_delta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Single round-trip compressed delta sync payload for Android/iOS mobile clients."""
    now = int(time.time())
    station = build_station_payload()
    remote = get_remote_access_config()
    mirror = get_ui_mirror()
    jobs = list_mobile_jobs(limit=15)
    profile = resolve_mobile_profile(headers or {})

    return {
        "ok": True,
        "version": "12.3.4",
        "sync_ts": now,
        "since_ts": int(since_ts or 0),
        "mobile_profile": profile,
        "routes": {
            "primary_lan_url": station.get("primary_lan_url", ""),
            "tailscale_url": remote.get("tailscale_url", ""),
    "handheld_fallback_url": station.get("handheld_fallback_url", ""),
            "remote_ready": remote.get("remote_ready", False),
        },
        "ui_mirror": mirror,
        "recommended_models": {
            "on_device_fast": ["gemma3-1b", "gemma4:e2b"],
            "home_mesh_heavy": ["gemma4:e4b", "gemma3:12b-it-q4_K_M", "gemma3:4b-it-q4_K_M"],
        },
        "jobs_summary": {
            "count": jobs["count"],
            "active": sum(1 for j in jobs["jobs"] if j.get("status") in ("queued", "running")),
            "recent": jobs["jobs"][:5],
        },
        "session_delta": session_delta or {"threads": [], "changed_count": 0},
    }
