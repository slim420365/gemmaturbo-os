"""Closed-Loop Hardware Calibration (Gemma Bench -> Gemma Studio -> GemmaTurbo OS)."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from .models import estimate_ram_gb, is_allowed_gemma_model, pick_handheld_fallback


def read_live_memory_gb() -> tuple[float, float]:
    total_gb, avail_gb = 8.0, 4.0
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("MemTotal:"):
                total_gb = int(line.split()[1]) / (1024 * 1024)
            elif line.startswith("MemAvailable:"):
                avail_gb = int(line.split()[1]) / (1024 * 1024)
    except Exception:
        pass
    return round(avail_gb, 2), round(total_gb, 2)


def compute_calibration_profile(bench_report: dict[str, Any] | None = None) -> dict[str, Any]:
    avail_gb, total_gb = read_live_memory_gb()
    cpu_cores = os.cpu_count() or 4
    thermal_peak_c = None

    if isinstance(bench_report, dict):
        hw = bench_report.get("hardware", bench_report)
        if isinstance(hw, dict):
            if hw.get("ram_total_gb"):
                total_gb = float(hw["ram_total_gb"])
            if hw.get("ram_free_gb"):
                avail_gb = float(hw["ram_free_gb"])
            if hw.get("cpu_cores"):
                cpu_cores = int(hw["cpu_cores"])
            if hw.get("peak_temp_c"):
                thermal_peak_c = float(hw["peak_temp_c"])

    # Safe thread & context sizing based on real hardware + thermal headroom
    safe_threads = max(2, min(cpu_cores - 1 if cpu_cores > 2 else cpu_cores, 8))
    if thermal_peak_c is not None and thermal_peak_c >= 82.0:
        safe_threads = max(2, safe_threads - 1)

    if total_gb <= 12.5:
        tier = "handheld_11gb"
        max_local_gb = max(2.5, round(total_gb * 0.48, 2))
        rec_ctx = 4096
        rec_batch = 128
        rec_model = "gemma4:e2b"
    elif total_gb <= 20.0:
        tier = "workstation_16gb"
        max_local_gb = round(total_gb * 0.62, 2)
        rec_ctx = 8192
        rec_batch = 256
        rec_model = "gemma4:e4b"
    else:
        tier = "workstation_32gb_plus"
        max_local_gb = round(total_gb * 0.72, 2)
        rec_ctx = 16384
        rec_batch = 512
        rec_model = "gemma3:12b-it-q4_K_M"

    return {
        "ok": True,
        "schema_version": "2.0",
        "tier": tier,
        "ram_total_gb": round(total_gb, 2),
        "ram_available_gb": round(avail_gb, 2),
        "cpu_cores": cpu_cores,
        "thermal_peak_c": thermal_peak_c,
        "safe_threads": safe_threads,
        "recommended_num_ctx": rec_ctx,
        "recommended_batch": rec_batch,
        "max_safe_local_model_gb": max_local_gb,
        "recommended_local_model": rec_model,
    }


def preflight_model_check(
    model_name: str,
    available_ram_gb: float | None = None,
    has_online_mesh_peer: bool = False,
    installed_models: list[str] | None = None,
) -> dict[str, Any]:
    if not is_allowed_gemma_model(model_name):
        return {
            "ok": False,
            "allowed": False,
            "action": "reject",
            "reason": "Only Gemma and Gemini models are permitted in Gemma Suite.",
        }

    avail = available_ram_gb if available_ram_gb is not None else read_live_memory_gb()[0]
    needed = estimate_ram_gb(model_name)
    # Keep at least 1.4 GB OS/compositor safety cushion
    safe_budget = max(0.5, round(avail - 1.4, 2))

    if needed <= safe_budget:
        return {
            "ok": True,
            "allowed": True,
            "action": "run_local",
            "model": model_name,
            "needed_gb": needed,
            "available_ram_gb": round(avail, 2),
            "safe_budget_gb": safe_budget,
            "reason": "Fits comfortably in live available RAM.",
        }

    if has_online_mesh_peer:
        return {
            "ok": True,
            "allowed": True,
            "action": "offload_to_mesh",
            "model": model_name,
            "needed_gb": needed,
            "available_ram_gb": round(avail, 2),
            "safe_budget_gb": safe_budget,
            "reason": f"{model_name} needs ~{needed} GB (safe local budget: {safe_budget} GB) — routing to desktop Compute Mesh peer.",
        }

    fallback = pick_handheld_fallback(installed_models)
    return {
        "ok": True,
        "allowed": True,
        "action": "step_down",
        "model": fallback,
        "requested_model": model_name,
        "needed_gb": needed,
        "available_ram_gb": round(avail, 2),
        "safe_budget_gb": safe_budget,
        "reason": f"{model_name} exceeds safe local RAM ({safe_budget} GB) and no Mesh peer is online — stepping down to {fallback}.",
    }
