"""Gemma Suite v10.5.2 — Task-Aware Model Recommender & Balanced Hardware Auto-Tuner."""
from __future__ import annotations

import os
import re
from typing import Any

TASK_PRESETS: dict[str, dict[str, Any]] = {
    "chat": {
        "label": "Quick Chat",
        "desc": "Everyday questions, snappy replies",
        "preferred_sizes": (3, 9),
        "code_bias": False,
        "temp": {"fast": 0.65, "normal": 0.55, "accurate": 0.4},
        "max_tok": {"fast": 1024, "normal": 2048, "accurate": 4096},
        "ctx_floor": {"fast": 4096, "normal": 4096, "accurate": 8192},
    },
    "code": {
        "label": "Build an App / Code",
        "desc": "Kotlin, Android, Python, debugging",
        "preferred_sizes": (7, 16),
        "code_bias": True,
        "temp": {"fast": 0.25, "normal": 0.2, "accurate": 0.12},
        "max_tok": {"fast": 2048, "normal": 4096, "accurate": -1},
        "ctx_floor": {"fast": 4096, "normal": 8192, "accurate": 12288},
    },
    "cad": {
        "label": "3D CAD / OpenSCAD",
        "desc": "Exact millimeter math & clean geometry",
        "preferred_sizes": (7, 16),
        "code_bias": True,
        "temp": {"fast": 0.2, "normal": 0.15, "accurate": 0.1},
        "max_tok": {"fast": 2048, "normal": 4096, "accurate": 8192},
        "ctx_floor": {"fast": 4096, "normal": 8192, "accurate": 12288},
    },
    "docs": {
        "label": "PDF / Research",
        "desc": "Long documents, summaries, extraction",
        "preferred_sizes": (4, 14),
        "code_bias": False,
        "temp": {"fast": 0.35, "normal": 0.25, "accurate": 0.15},
        "max_tok": {"fast": 2048, "normal": 4096, "accurate": 8192},
        "ctx_floor": {"fast": 8192, "normal": 8192, "accurate": 12288},
    },
    "writing": {
        "label": "Writing & Editing",
        "desc": "Emails, guides, brainstorming",
        "preferred_sizes": (4, 14),
        "code_bias": False,
        "temp": {"fast": 0.7, "normal": 0.6, "accurate": 0.5},
        "max_tok": {"fast": 2048, "normal": 4096, "accurate": 4096},
        "ctx_floor": {"fast": 4096, "normal": 8192, "accurate": 8192},
    },
    "agent": {
        "label": "DeepAgent Multi-Step",
        "desc": "Tool calling & automated file edits",
        "preferred_sizes": (7, 16),
        "code_bias": True,
        "temp": {"fast": 0.25, "normal": 0.2, "accurate": 0.15},
        "max_tok": {"fast": 2048, "normal": 4096, "accurate": -1},
        "ctx_floor": {"fast": 8192, "normal": 8192, "accurate": 12288},
    },
}


def detect_host_resources() -> dict[str, Any]:
    """Detect RAM (GB), logical/physical CPU threads, and optional VRAM cleanly."""
    logical = os.cpu_count() or 4
    ram_gb = 8.0
    try:
        if os.path.exists("/proc/meminfo"):
            for line in open("/proc/meminfo", encoding="utf-8"):
                if line.startswith("MemTotal:"):
                    ram_gb = round(int(line.split()[1]) / (1024 * 1024), 1)
                    break
    except Exception:
        pass
    # Conservative physical core estimate to keep desktop responsive
    physical = max(1, logical // 2) if logical >= 4 else max(1, logical - 1)
    return {
        "ram_gb": ram_gb,
        "logical_cores": logical,
        "balanced_threads": max(1, min(physical if logical >= 4 else logical - 1, logical)),
        "vram_gb": 0.0,
    }


def estimate_model_gb(model_name: str, size_bytes: int = 0) -> float:
    if size_bytes and size_bytes > 0:
        return round(size_bytes / (1024 ** 3) * 1.18, 1)  # ~18% KV/runtime overhead
    m = re.search(r"(\d+(?:\.\d+)?)\s*b", model_name.lower())
    if m:
        params = float(m.group(1))
        return round(params * 0.68 + 0.9, 1)  # rough Q4_K_M footprint
    return 4.5


def build_tuning_profiles(task: str, hw: dict[str, Any]) -> dict[str, dict[str, Any]]:
    preset = TASK_PRESETS.get(task, TASK_PRESETS["chat"])
    ram_gb = float(hw.get("ram_gb") or 8.0)
    vram_gb = float(hw.get("vram_gb") or 0.0)
    base_threads = int(hw.get("balanced_threads") or 2)
    logical = int(hw.get("logical_cores") or max(2, base_threads))

    if ram_gb <= 8.5 and vram_gb < 6:
        ctx_map = {"fast": 2048, "normal": 4096, "accurate": 6144}
        batch_map = {"fast": 128, "normal": 128, "accurate": 256}
        keep_map = {"fast": "5m", "normal": "10m", "accurate": "15m"}
    elif ram_gb <= 18.0 and vram_gb < 10:
        ctx_map = {"fast": 4096, "normal": 8192, "accurate": 12288}
        batch_map = {"fast": 128, "normal": 256, "accurate": 256}
        keep_map = {"fast": "5m", "normal": "15m", "accurate": "30m"}
    else:
        ctx_map = {"fast": 4096, "normal": 8192, "accurate": 16384}
        batch_map = {"fast": 256, "normal": 256, "accurate": 512}
        keep_map = {"fast": "10m", "normal": "30m", "accurate": "60m"}

    profiles: dict[str, dict[str, Any]] = {}
    for mode in ("fast", "normal", "accurate"):
        ctx = max(ctx_map[mode], min(preset["ctx_floor"][mode], ctx_map["accurate"]))
        threads = max(1, min(logical - 1 if logical > 2 else 1, base_threads if mode != "fast" else max(1, int(logical * 0.75))))
        profiles[mode] = {
            "mode": mode,
            "num_ctx": ctx,
            "num_thread": threads,
            "num_batch": batch_map[mode],
            "temperature": preset["temp"][mode],
            "repeat_penalty": 1.05 if mode == "fast" else (1.08 if mode == "normal" else 1.10),
            "num_predict": preset["max_tok"][mode],
            "keep_alive": keep_map[mode],
            "compute_mode": "auto" if vram_gb < 4 else ("gpu_balanced" if mode != "accurate" else "gpu_max"),
        }
    return profiles


def recommend_for_task(task: str, models: list[dict[str, Any]], profile: str = "normal", hw: dict[str, Any] | None = None) -> dict[str, Any]:
    task = task if task in TASK_PRESETS else "chat"
    profile = profile if profile in ("fast", "normal", "accurate") else "normal"
    hw = hw or detect_host_resources()
    ram_budget = max(3.5, float(hw["ram_gb"]) * 0.72 + float(hw.get("vram_gb") or 0.0))
    preset = TASK_PRESETS[task]

    scored: list[dict[str, Any]] = []
    for m in models:
        name = str(m.get("name") or m.get("model") or "")
        if not name:
            continue
        est_gb = estimate_model_gb(name, int(m.get("size") or 0))
        fits = est_gb <= ram_budget
        tight = (not fits) and (est_gb <= ram_budget * 1.25)
        fit_label = "Fits Comfortably" if fits else ("Tight on RAM" if tight else "Too Heavy")
        fit_level = "good" if fits else ("warn" if tight else "bad")

        # Parse parameter count for scoring
        pm = re.search(r"(\d+(?:\.\d+)?)\s*b", name.lower())
        params = float(pm.group(1)) if pm else 7.0
        lo, hi = preset["preferred_sizes"]
        size_score = 40 if lo <= params <= hi else max(5, 30 - abs(params - (lo + hi) / 2) * 2)
        fit_score = 50 if fits else (18 if tight else -40)
        code_bonus = 18 if (preset["code_bias"] and any(k in name.lower() for k in ("codegemma", "gemma4", "gemma3", "gemini", "code"))) else 0
        total = round(size_score + fit_score + code_bonus, 1)

        role = (
            "Best for Code" if (preset["code_bias"] and any(k in name.lower() for k in ("codegemma", "gemma4", "gemma3", "gemini")))
            else ("Fastest" if params <= 4.5 else "Balanced All-Rounder")
        )
        scored.append({
            "name": name,
            "est_ram_gb": est_gb,
            "fit_label": fit_label,
            "fit_level": fit_level,
            "role": role,
            "score": total,
            "profiles": build_tuning_profiles(task, hw),
        })

    scored.sort(key=lambda x: x["score"], reverse=True)
    best = scored[0] if scored else None
    pull_suggestion = "gemma4:12b" if hw["ram_gb"] >= 14 else "gemma4:4b"
    reason = (
        f"Recommended for {preset['label']} on {hw['ram_gb']:.0f} GB RAM ({hw['balanced_threads']} balanced threads): "
        f"{best['name']} in {profile.title()} mode ({best['est_ram_gb']} GB est.)."
        if best else f"No local models installed yet — pull {pull_suggestion} for {preset['label']}."
    )
    return {
        "task": task,
        "task_label": preset["label"],
        "profile": profile,
        "hardware": hw,
        "recommended": best,
        "tuning": best["profiles"][profile] if best else build_tuning_profiles(task, hw)[profile],
        "models": scored,
        "pull_suggestion": pull_suggestion,
        "reason": reason,
        "tasks": {k: {"label": v["label"], "desc": v["desc"]} for k, v in TASK_PRESETS.items()},
    }
