"""Smart Auto-Escalate Router (Local Gemma -> Cloud Gemini with strict, high thresholds).

Designed to keep everyday, fast, and private prompts 100% local on Ollama Gemma, and ONLY
offload a turn to Cloud Gemini when the local machine / model would genuinely struggle or
take too long (massive context/files, heavy multi-step engineering/codebase work, or a
capability mismatch like vision on a text-only local model).
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from . import advisor, db, gemini_cloud, hw_optimizer

SMART_PREFS_PATH = db.DATA_DIR / "smart_prefs.json"

DEFAULT_SMART_PREFS: dict[str, Any] = {
    "auto_escalate_mode": "light",           # "off" | "light" | "balanced" | "high"
    "auto_escalate_model": "gemini:gemini-3.5-flash-lite",
    "memory_enabled": True,
    "memory_auto_capture": True,
}

_LOCAL_ONLY_CUES = (
    "stay local", "local only", "keep local", "offline", "don't use gemini",
    "do not use gemini", "no cloud", "gemma only", "keep private", "private only",
)

_HEAVY_REASONING_RE = re.compile(
    r"\b(architect|architecture|system design|refactor|rewrite the entire|full codebase|"
    r"comprehensive analysis|deep dive|formal proof|mathematical proof|multi-step|"
    r"audit this|security audit|root cause analysis|compare and contrast in detail|"
    r"step-by-step migration|research report|literature review|benchmark analysis|"
    r"debug this entire|production-ready implementation|full specification)\b",
    re.I,
)

_MULTI_PART_RE = re.compile(r"(^|\n)\s*(?:\d+[.)]|[-*]\s+\*\*|#{2,3}\s+)", re.M)


def get_smart_prefs() -> dict[str, Any]:
    prefs = dict(DEFAULT_SMART_PREFS)
    if SMART_PREFS_PATH.exists():
        try:
            raw = json.loads(SMART_PREFS_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                for k in DEFAULT_SMART_PREFS:
                    if k in raw and raw[k] is not None:
                        prefs[k] = raw[k]
        except Exception:
            pass
    _legacy_map = {"strict": "light", "relaxed": "high"}
    prefs["auto_escalate_mode"] = _legacy_map.get(str(prefs["auto_escalate_mode"]).strip().lower(), str(prefs["auto_escalate_mode"]).strip().lower())
    if prefs["auto_escalate_mode"] not in ("off", "light", "balanced", "high"):
        prefs["auto_escalate_mode"] = "light"
    if not str(prefs["auto_escalate_model"]).startswith("gemini:"):
        prefs["auto_escalate_model"] = "gemini:gemini-3.5-flash-lite"
    prefs["memory_enabled"] = bool(prefs["memory_enabled"])
    prefs["memory_auto_capture"] = bool(prefs["memory_auto_capture"])
    return prefs


def save_smart_prefs(updates: dict[str, Any]) -> dict[str, Any]:
    prefs = get_smart_prefs()
    if "auto_escalate_mode" in updates and updates["auto_escalate_mode"] is not None:
        _raw_m = str(updates["auto_escalate_mode"]).strip().lower()
        _m = {"strict": "light", "relaxed": "high"}.get(_raw_m, _raw_m)
        if _m in ("off", "light", "balanced", "high"):
            prefs["auto_escalate_mode"] = _m
    if "auto_escalate_model" in updates and str(updates["auto_escalate_model"]).startswith("gemini:"):
        prefs["auto_escalate_model"] = str(updates["auto_escalate_model"])
    if "memory_enabled" in updates and updates["memory_enabled"] is not None:
        prefs["memory_enabled"] = bool(updates["memory_enabled"])
    if "memory_auto_capture" in updates and updates["memory_auto_capture"] is not None:
        prefs["memory_auto_capture"] = bool(updates["memory_auto_capture"])
    db.DATA_DIR.mkdir(parents=True, exist_ok=True)
    SMART_PREFS_PATH.write_text(json.dumps(prefs, indent=2), encoding="utf-8")
    try:
        os.chmod(SMART_PREFS_PATH, 0o600)
    except OSError:
        pass
    return prefs


def _estimate_tokens(messages: list[dict[str, Any]], prompt: str) -> int:
    total_chars = len(prompt or "")
    for m in messages or []:
        total_chars += len(m.get("content") or "")
        total_chars += len(m.get("thinking") or "") // 3
    return max(1, int(total_chars / 3.8))


def evaluate_auto_escalation(
    *,
    model_name: str,
    caps: dict[str, Any],
    prompt: str,
    messages_list: list[dict[str, Any]],
    images: list[str],
    runtime_options: dict[str, Any],
    hw_profile: dict[str, Any],
    mode_override: str | None = None,
) -> dict[str, Any]:
    """Decide whether to auto-escalate this single turn to Cloud Gemini.

    Returns:
        {
          "escalate": bool,
          "target_model": str,
          "reason": str,
          "score": int,
          "est_tokens": int,
        }
    """
    prefs = get_smart_prefs()
    mode = (mode_override or prefs["auto_escalate_mode"] or "off").strip().lower()
    target_model = prefs.get("auto_escalate_model") or "gemini:gemini-3.5-flash-lite"

    base = {
        "escalate": False,
        "target_model": model_name,
        "reason": "",
        "score": 0,
        "est_tokens": _estimate_tokens(messages_list, prompt),
    }

    # Hard guards: never silently escalate when disabled, already on cloud, no key, or user wants local
    if mode == "off" or gemini_cloud.is_cloud_gemini(model_name):
        return base
    if not advisor.get_gemini_key():
        return base

    p_text = (prompt or "").strip()
    p_low = p_text.lower()
    if any(cue in p_low for cue in _LOCAL_ONLY_CUES):
        return base

    est_tokens = base["est_tokens"]
    prompt_chars = len(p_text)
    local_ctx = int(runtime_options.get("num_ctx") or caps.get("context_length") or 8192)
    gpu_offload = bool((hw_profile.get("gpu") or {}).get("gpu_offload", False))
    params_b = hw_optimizer._parse_param_billions(str(caps.get("parameter_size") or ""), model_name)

    # 1. Capability mismatch: user attached images on a non-vision local model
    if images and not caps.get("vision"):
        return {
            "escalate": True,
            "target_model": target_model,
            "reason": f"{model_name} has no Vision support — routed image turn to Cloud Gemini",
            "score": 100,
            "est_tokens": est_tokens,
        }

    # Normalize legacy mode names if passed via mode_override
    mode = {"strict": "light", "relaxed": "high"}.get(mode, mode)
    # 3 active escalation levels: 1 light (minimal offload) | 2 balanced | 3 high (proactive)
    if mode == "light":
        token_limit, prompt_char_limit, score_threshold = 7000, 14000, 75
    elif mode == "balanced":
        token_limit, prompt_char_limit, score_threshold = 4500, 8500, 50
    else:  # high
        token_limit, prompt_char_limit, score_threshold = 2500, 3500, 30

    # 2. Context / Prefill Overload (CPU-only prefill would stall or exceed local context window)
    ctx_ratio = est_tokens / max(2048, local_ctx)
    if est_tokens >= token_limit or ctx_ratio >= 0.82 or prompt_chars >= prompt_char_limit:
        chosen = "gemini:gemini-3.8-flash" if est_tokens >= 18000 else target_model
        return {
            "escalate": True,
            "target_model": chosen,
            "reason": f"Heavy context ({est_tokens:,} est. tokens) exceeds fast local CPU threshold",
            "score": 92,
            "est_tokens": est_tokens,
        }

    # Fast-path guard: normal short prompts with modest history stay local
    fast_char_cap = 260 if mode == "relaxed" else 550
    fast_tok_cap = 1800 if mode == "relaxed" else 3500
    if prompt_chars < fast_char_cap and est_tokens < fast_tok_cap and not images:
        if mode != "relaxed" and not (params_b <= 2.2 and len(_HEAVY_REASONING_RE.findall(p_text)) >= 2):
            return base
        if mode == "relaxed" and len(_HEAVY_REASONING_RE.findall(p_text)) == 0 and "```" not in p_text:
            return base

    # 3. Composite Heavy-Workload Complexity Score (0..100, deterministic & 0ms)
    score = 0
    reasons: list[str] = []

    # Prompt length / attached file payload weight
    if prompt_chars >= 6000:
        score += 42
        reasons.append(f"large input ({prompt_chars:,} chars)")
    elif prompt_chars >= 2800:
        score += 24
        reasons.append("long prompt/document")
    elif prompt_chars >= 1200:
        score += 12

    # Code / stack-trace / multi-file density
    code_fences = p_text.count("```") // 2
    line_count = p_text.count("\n") + 1
    if code_fences >= 2 or line_count >= 75:
        score += 30
        reasons.append("large code/log payload")
    elif code_fences == 1 and line_count >= 35:
        score += 18
        reasons.append("substantial code block")

    # Deep multi-step / architecture / research language
    heavy_hits = len(_HEAVY_REASONING_RE.findall(p_text))
    if heavy_hits >= 2:
        score += 28
        reasons.append("deep multi-step analysis")
    elif heavy_hits == 1:
        score += 14

    # Multi-part structured requirements (many numbered/bulleted sub-tasks)
    multi_parts = len(_MULTI_PART_RE.findall(p_text))
    if multi_parts >= 5:
        score += 18
        reasons.append(f"{multi_parts}-part breakdown")
    elif multi_parts >= 3:
        score += 10

    # Growing conversation load on CPU-only machine
    if not gpu_offload and est_tokens >= 3200:
        score += 18
        reasons.append(f"{est_tokens:,} est. context tokens on CPU")

    # Tiny local model attempting heavy work
    if params_b <= 2.2 and (heavy_hits >= 1 or code_fences >= 1 or prompt_chars >= 1500):
        score += 22
        reasons.append(f"heavy task for {params_b:g}B local model")

    score = min(100, score)
    if score >= score_threshold:
        chosen = "gemini:gemini-3.8-flash" if score >= 92 and target_model == "gemini:gemini-3.5-flash-lite" else target_model
        why = ", ".join(reasons[:2]) if reasons else "high complexity workload"
        return {
            "escalate": True,
            "target_model": chosen,
            "reason": f"Heavy workload ({why})",
            "score": score,
            "est_tokens": est_tokens,
        }

    base["score"] = score
    return base
