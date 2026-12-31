"""Gemma Suite v12.3.4 — Live Gemma Bench Telemetry Stream & Gemma Diagnostic Summaries."""
from __future__ import annotations

import time
from typing import Any

import httpx

from gemma_core.models import is_allowed_gemma_model

_LIVE_STATIONS: dict[str, dict[str, Any]] = {}


def ingest_telemetry(station_id: str, metrics: dict[str, Any]) -> dict[str, Any]:
    sid = (station_id or "bench-station").strip()
    now = int(time.time())
    rec = {
        "station_id": sid,
        "hostname": str(metrics.get("hostname") or sid),
        "cpu_temp_c": metrics.get("cpu_temp_c"),
        "gpu_temp_c": metrics.get("gpu_temp_c"),
        "ram_errors": int(metrics.get("ram_errors") or 0),
        "smart_health": str(metrics.get("smart_health") or "OK"),
        "power_watts": metrics.get("power_watts"),
        "status": str(metrics.get("status") or "running"),
        "updated_at": now,
    }
    _LIVE_STATIONS[sid] = rec
    return {"ok": True, "station": rec}


def list_live_telemetry() -> dict[str, Any]:
    now = int(time.time())
    # Keep stations seen in the last 30 minutes
    active = [v for v in _LIVE_STATIONS.values() if now - int(v.get("updated_at") or 0) <= 1800]
    return {"ok": True, "count": len(active), "stations": active}


def _deterministic_summary(m: dict[str, Any]) -> dict[str, Any]:
    flags: list[str] = []
    cpu_t = m.get("cpu_temp_c")
    ram_err = int(m.get("ram_errors") or 0)
    smart = str(m.get("smart_health") or "OK").upper()
    if cpu_t is not None and float(cpu_t) >= 85.0:
        flags.append(f"High CPU temperature ({cpu_t}°C) — inspect cooling/paste.")
    if ram_err > 0:
        flags.append(f"Detected {ram_err} RAM error(s) — reseat or test DIMMs individually.")
    if smart not in ("OK", "PASSED", "HEALTHY"):
        flags.append(f"Storage SMART status is {smart} — back up data immediately.")
    grade = "PASS" if not flags else ("FAIL" if ram_err > 0 or smart not in ("OK", "PASSED", "HEALTHY") else "WARN")
    summary = (
        f"Hardware health is {grade} for {m.get('hostname', 'tested machine')}. "
        + ("All thermal, memory, and storage checks passed cleanly." if not flags else " ".join(flags))
    )
    return {"grade": grade, "flags": flags, "summary": summary, "engine": "deterministic-fallback"}


async def summarize_bench_report(
    metrics: dict[str, Any],
    model: str = "gemma4:e4b",
    use_ollama: bool = True,
) -> dict[str, Any]:
    if not is_allowed_gemma_model(model):
        return {"ok": False, "error": "Only Gemma and Gemini models are permitted."}

    base = _deterministic_summary(metrics)
    if not use_ollama:
        return {"ok": True, "model": model, **base}

    prompt = (
        "Write a concise 3-sentence plain-English hardware diagnostic summary for this Gemma Bench telemetry: "
        f"{metrics}"
    )
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            r = await client.post(
                "http://127.0.0.1:11434/api/generate",
                json={"model": model, "prompt": prompt, "stream": False},
            )
            if r.status_code == 200:
                txt = (r.json().get("response") or "").strip()
                if txt:
                    return {"ok": True, "model": model, "grade": base["grade"], "flags": base["flags"], "summary": txt, "engine": "ollama-gemma"}
    except Exception:
        pass
    return {"ok": True, "model": model, **base}
