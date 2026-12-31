"""Gemma Suite v10.5.2 — 5-Stop Compute Balance Slider, Per-Message Override & Transparency.

Beginner-friendly routing layer connecting the 5-stop slider directly to smart_router.py:
  1. local_only   (0% cloud)   — 100% private on local hardware/mesh
  2. local_first  (25% cloud)  — local default, Gemini only for huge/complex tasks
  3. smart_hybrid (50% cloud)  — balanced default (local everyday, Gemini heavy/web)
  4. gemini_first (75% cloud)  — Gemini default, local fallback when offline/private
  5. gemini_only  (100% cloud) — always route to Gemini cloud
"""
from __future__ import annotations

import json
from typing import Any

from . import db, smart_router

PREFS_PATH = db.DATA_DIR / "compute_balance.json"

STOPS: list[dict[str, Any]] = [
    {
        "id": "local_only",
        "index": 0,
        "label": "Local Only",
        "short_label": "Local",
        "cloud_pct": 0,
        "escalate_mode": "off",
        "plain_summary": "100% private on your devices. Nothing leaves your home network.",
        "color": "#10b981",
    },
    {
        "id": "local_first",
        "index": 1,
        "label": "Local First",
        "short_label": "Mostly Local",
        "cloud_pct": 25,
        "escalate_mode": "light",
        "plain_summary": "Uses your local cluster first; only asks Gemini for very large files or hard tasks.",
        "color": "#3b82f6",
    },
    {
        "id": "smart_hybrid",
        "index": 2,
        "label": "Smart Hybrid",
        "short_label": "Hybrid",
        "cloud_pct": 50,
        "escalate_mode": "balanced",
        "plain_summary": "Best default: fast local answers for everyday chats, Gemini for heavy reasoning or web.",
        "color": "#8b5cf6",
    },
    {
        "id": "gemini_first",
        "index": 3,
        "label": "Gemini First",
        "short_label": "Mostly Gemini",
        "cloud_pct": 75,
        "escalate_mode": "high",
        "plain_summary": "Uses Gemini for top quality; drops back to your local cluster for quick/offline chats.",
        "color": "#f59e0b",
    },
    {
        "id": "gemini_only",
        "index": 4,
        "label": "Gemini Only",
        "short_label": "Gemini",
        "cloud_pct": 100,
        "escalate_mode": "high",
        "plain_summary": "Always routes to Gemini cloud for maximum capability.",
        "color": "#ef4444",
    },
]

STOP_BY_ID: dict[str, dict[str, Any]] = {s["id"]: s for s in STOPS}

VALID_OVERRIDES = ("default", "local", "hybrid", "gemini")

_PRIVATE_CUES = (
    "stay local", "local only", "keep local", "offline", "no cloud",
    "private only", "gemma only", "do not use gemini", "don't use gemini",
)

_HEAVY_CUES = (
    "architect", "refactor", "security audit", "full codebase",
    "deep dive", "mathematical proof", "formal proof", "comprehensive analysis",
    "latest news", "search the web", "current price",
)


def get_balance_prefs() -> dict[str, Any]:
    prefs: dict[str, Any] = {
        "stop": "smart_hybrid",
        "pro_transparency": False,
    }
    if PREFS_PATH.exists():
        try:
            raw = json.loads(PREFS_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                stop = str(raw.get("stop") or "").strip().lower()
                if stop in STOP_BY_ID:
                    prefs["stop"] = stop
                if "pro_transparency" in raw:
                    prefs["pro_transparency"] = bool(raw["pro_transparency"])
        except Exception:
            pass
    info = STOP_BY_ID[prefs["stop"]]
    return {
        "ok": True,
        "stop": prefs["stop"],
        "stop_info": info,
        "pro_transparency": prefs["pro_transparency"],
        "stops": STOPS,
    }


def save_balance_prefs(updates: dict[str, Any]) -> dict[str, Any]:
    cur = get_balance_prefs()
    stop = cur["stop"]
    pro_transparency = bool(cur["pro_transparency"])

    if "stop" in updates and updates["stop"] is not None:
        cand = str(updates["stop"]).strip().lower()
        if cand in STOP_BY_ID:
            stop = cand
        elif cand.isdigit() and 0 <= int(cand) < len(STOPS):
            stop = STOPS[int(cand)]["id"]
    elif "index" in updates and updates["index"] is not None:
        idx = max(0, min(len(STOPS) - 1, int(updates["index"])))
        stop = STOPS[idx]["id"]

    if "pro_transparency" in updates and updates["pro_transparency"] is not None:
        pro_transparency = bool(updates["pro_transparency"])

    db.DATA_DIR.mkdir(parents=True, exist_ok=True)
    PREFS_PATH.write_text(
        json.dumps({"stop": stop, "pro_transparency": pro_transparency}, indent=2),
        encoding="utf-8",
    )

    try:
        smart_router.save_smart_prefs({"auto_escalate_mode": STOP_BY_ID[stop]["escalate_mode"]})
    except Exception:
        pass

    return get_balance_prefs()


def decide_balance_route(
    prompt: str = "",
    *,
    override: str | None = None,
    has_attachments: bool = False,
    needs_vision: bool = False,
    token_estimate: int = 0,
    local_cluster_online: bool = True,
    pro_transparency: bool | None = None,
) -> dict[str, Any]:
    prefs = get_balance_prefs()
    stop = prefs["stop"]
    stop_info = prefs["stop_info"]
    show_why = prefs["pro_transparency"] if pro_transparency is None else bool(pro_transparency)

    ov = str(override or "default").strip().lower()
    if ov not in VALID_OVERRIDES:
        ov = "default"

    text_l = (prompt or "").lower()
    factors: list[str] = []

    if ov != "default":
        target = ov
        factors.append(f"Per-message quick override set to {ov.title()}")
        reason = f"You picked {ov.title()} for this message only (slider stays on {stop_info['label']})."
        return {
            "ok": True,
            "stop": stop,
            "stop_label": stop_info["label"],
            "target": target,
            "override_used": ov,
            "split_hint": "100% local" if target == "local" else ("100% Gemini" if target == "gemini" else "50/50 split"),
            "pro_transparency": show_why,
            "reason": reason,
            "factors": factors,
        }

    if any(cue in text_l for cue in _PRIVATE_CUES):
        factors.append("Privacy phrase detected in prompt")
        return {
            "ok": True,
            "stop": stop,
            "stop_label": stop_info["label"],
            "target": "local",
            "override_used": None,
            "split_hint": "100% local",
            "pro_transparency": show_why,
            "reason": "Privacy cue detected — keeping this prompt strictly on your local hardware.",
            "factors": factors,
        }

    heavy = any(cue in text_l for cue in _HEAVY_CUES) or token_estimate >= 6000
    if heavy:
        factors.append("Heavy reasoning, web/freshness, or large context")
    if has_attachments:
        factors.append("Attachments present")
    if needs_vision:
        factors.append("Vision capability requested")
    if not local_cluster_online:
        factors.append("No local cluster online")

    if stop == "local_only":
        target = "local"
        reason = "Slider is on Local Only — keeping everything on your devices."
    elif stop == "gemini_only":
        target = "gemini"
        reason = "Slider is on Gemini Only — routing directly to Gemini cloud."
    elif not local_cluster_online:
        target = "gemini"
        reason = "Local cluster appears offline — failing over smoothly to Gemini."
    elif stop == "local_first":
        if needs_vision or (heavy and token_estimate >= 10000):
            target = "hybrid"
            reason = "Local First escalated a very large/vision task into Hybrid assist with Gemini."
        else:
            target = "local"
            reason = "Local First keeps this turn on your local cluster."
    elif stop == "smart_hybrid":
        if needs_vision:
            target = "gemini"
            reason = "Smart Hybrid routed vision input to Gemini."
        elif heavy or has_attachments:
            target = "hybrid"
            reason = "Smart Hybrid blended local preprocessing with Gemini reasoning."
        else:
            target = "local"
            reason = "Everyday prompt — Smart Hybrid answered locally for speed and privacy."
    else:  # gemini_first
        if len(prompt or "") <= 160 and not heavy and not has_attachments and not needs_vision:
            target = "hybrid"
            reason = "Gemini First used Hybrid quick-lane for a short chat."
        else:
            target = "gemini"
            reason = "Gemini First routed to Gemini for top quality."

    split_map = {
        "local": "100% local",
        "hybrid": f"{100 - stop_info['cloud_pct']}% local / {stop_info['cloud_pct']}% Gemini",
        "gemini": "100% Gemini",
    }
    return {
        "ok": True,
        "stop": stop,
        "stop_label": stop_info["label"],
        "target": target,
        "override_used": None,
        "split_hint": split_map[target],
        "pro_transparency": show_why,
        "reason": reason,
        "factors": factors or [f"Default rule for {stop_info['label']}"],
    }
