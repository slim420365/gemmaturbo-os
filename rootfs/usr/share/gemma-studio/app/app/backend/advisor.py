"""Smart Model Advisor: recommends the best local Gemma model (and tuning preset) for any task.

Works 100% locally with zero API keys via capability + hardware scoring, and optionally
uses Google's Gemini API (Gemini 3 / 2.5 Flash) if the user saves a Gemini API key.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

import httpx

from . import db, hw_optimizer
from .catalog import GEMMA_CATALOG

GEMINI_KEY_PATH = db.DATA_DIR / "gemini_api_key.txt"
DEFAULT_GEMINI_ROUTER_MODEL = os.environ.get("GEMMA_ADVISOR_GEMINI_MODEL", "gemini-3.5-flash-lite")


def get_gemini_key() -> str:
    env_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if env_key:
        return env_key
    if GEMINI_KEY_PATH.exists():
        k = GEMINI_KEY_PATH.read_text(encoding="utf-8").strip()
        if k:
            return k
    # v11.0.0: Auto-import saved Gemini API key from Accounts & Cloud vault files
    for candidate in (
        db.DATA_DIR / "gemini_api_key.txt",
        db.DATA_DIR / "api_vault.json",
        db.DATA_DIR / "integrations.json",
        db.DATA_DIR / "account_sync.json",
    ):
        try:
            if not candidate.exists():
                continue
            if candidate.suffix == ".txt":
                val = candidate.read_text(encoding="utf-8").strip()
                if val:
                    return val
            else:
                data = json.loads(candidate.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    for key_name in ("gemini_api_key", "google_gemini_api_key", "GEMINI_API_KEY", "api_key"):
                        v = data.get(key_name)
                        if isinstance(v, str) and v.strip():
                            return v.strip()
                    keys_obj = data.get("keys") or data.get("vault") or {}
                    if isinstance(keys_obj, dict):
                        for kn in ("gemini", "google_gemini", "gemini_api_key"):
                            v = keys_obj.get(kn)
                            if isinstance(v, str) and v.strip():
                                return v.strip()
        except Exception:
            pass
    return ""


def save_gemini_key(api_key: str) -> bool:
    db.DATA_DIR.mkdir(parents=True, exist_ok=True)
    clean = (api_key or "").strip()
    if not clean:
        if GEMINI_KEY_PATH.exists():
            GEMINI_KEY_PATH.unlink()
        return False
    GEMINI_KEY_PATH.write_text(clean, encoding="utf-8")
    os.chmod(GEMINI_KEY_PATH, 0o600)
    return True


def _detect_task_signals(prompt: str) -> dict[str, Any]:
    """Classify the user's goal into capability needs and recommended speed/accuracy preset."""
    p = prompt.lower()
    needs_vision = bool(re.search(r"\b(image|photo|picture|screenshot|diagram|schematic|look at|see|ocr|pdf scan|camera|visual)\b", p))
    needs_tools = bool(re.search(r"\b(google drive|google doc|google sheet|gmail|calendar|email|search the web|search google|look up|latest|current|weather|news|freecad|blender|orcaslicer|stl|3d|cad|system info|disk|cpu)\b", p))
    needs_code_cad = bool(re.search(r"\b(code|python|javascript|bash|script|debug|fix|refactor|sql|html|css|freecad|blender|parametric|stl|3d|cad|circuit|pcb|microcontroller|esp32|arduino|firmware)\b", p))
    needs_deep = bool(re.search(r"\b(reason|think|math|proof|analyz|architect|plan|complex|step by step|strategy|compare|research|design|troubleshoot|diagnose)\b", p))
    needs_translate = bool(re.search(r"\b(translat|spanish|french|german|japanese|italian|chinese|portuguese|language)\b", p))
    needs_medical = bool(re.search(r"\b(medical|symptom|diagnosis|lab result|clinical|prescription|anatomy)\b", p))
    wants_fast = bool(re.search(r"\b(quick|fast|short|brief|simple|summarize|tldr|rewrite|draft|chat|casual|brainstorm)\b", p))

    if needs_code_cad:
        preset = "precise"
    elif needs_deep:
        preset = "deep"
    elif wants_fast and not needs_deep:
        preset = "fast"
    else:
        preset = "balanced"

    return {
        "vision": needs_vision,
        "tools": needs_tools,
        "code_cad": needs_code_cad,
        "deep": needs_deep,
        "translate": needs_translate,
        "medical": needs_medical,
        "fast": wants_fast,
        "preset": preset,
    }


def _score_candidate(
    name: str,
    caps: dict[str, Any],
    size_gb: float,
    signals: dict[str, Any],
    ram_gb: float,
) -> tuple[float, list[str]]:
    """Score a Gemma model for the user's task & hardware."""
    score = 50.0
    reasons: list[str] = []
    lname = name.lower()
    params_b = hw_optimizer._parse_param_billions(caps.get("parameter_size", ""), name)

    # Hardware fit
    if ram_gb <= 18.0:
        if size_gb > 11.0 or params_b >= 20.0:
            score -= 45.0
            reasons.append("too heavy for 16 GB RAM")
        elif params_b <= 5.5:
            score += 12.0
        elif params_b <= 13.0:
            score += 4.0

    # Embedding-only models cannot chat
    if caps.get("embedding_only"):
        return -100.0, ["embedding-only model"]

    # Capability matching
    if signals["vision"]:
        if caps.get("vision"):
            score += 30.0
            reasons.append("supports Vision")
        else:
            score -= 25.0

    if signals["tools"]:
        if caps.get("tools"):
            score += 28.0
            reasons.append("supports native Tool Calling")
        else:
            score -= 20.0

    if signals["deep"] or signals["code_cad"]:
        if caps.get("thinking"):
            score += 24.0
            reasons.append("has Thinking mode for deeper reasoning")
        if params_b >= 4.0:
            score += 14.0
            reasons.append(f"{params_b:g}B size handles complex logic cleanly")
        elif params_b <= 1.5:
            score -= 10.0

    if signals["fast"] and not (signals["deep"] or signals["code_cad"]):
        if params_b <= 2.5:
            score += 22.0
            reasons.append("ultra-fast response speed on CPU")
        elif params_b <= 5.0:
            score += 10.0
            reasons.append("fast and responsive")

    if signals["translate"] and "translate" in lname:
        score += 35.0
        reasons.append("purpose-built for translation")
    if signals["medical"] and "medgemma" in lname:
        score += 35.0
        reasons.append("specialized for medical/health understanding")
    if signals["code_cad"] and "codegemma" in lname:
        score += 15.0
        reasons.append("code-specialized Gemma variant")

    # Generational boost (Gemma 4 > Gemma 3 > Gemma 2)
    if "gemma4" in lname or "gemma-4" in lname:
        score += 14.0
    elif "gemma3" in lname or "gemma-3" in lname:
        score += 7.0

    return score, reasons


async def _ask_gemini_router(
    api_key: str,
    prompt: str,
    installed_summary: list[dict[str, Any]],
    catalog_summary: list[dict[str, Any]],
    hw: dict[str, Any],
) -> dict[str, Any] | None:
    """Optionally use Google's Gemini API (Gemini 3 / 2.5 Flash) to pick the best Gemma model."""
    system_msg = (
        "You are the Model Advisor inside Gemma Studio on a Fedora Linux desktop. "
        "Given the user's goal, their hardware, their installed local Gemma models, and the installable Gemma catalog, "
        "pick the single best INSTALLED Gemma model to start with right now, choose the best preset "
        "('fast', 'balanced', 'deep', or 'precise'), write a crisp 1-sentence reason, and optionally suggest one "
        "better NOT-YET-INSTALLED catalog model if it fits their RAM and meaningfully improves the task. "
        "Respond ONLY with valid JSON: "
        '{"recommended_model":"<exact installed name>","preset":"fast|balanced|deep|precise",'
        '"reason":"<1 concise sentence>","install_suggestion":{"tag":"<catalog tag>","reason":"<1 short sentence>"}|null}'
    )
    user_payload = json.dumps(
        {
            "task": prompt,
            "hardware": {
                "cpu": hw.get("cpu_model"),
                "cores": hw.get("physical_cores"),
                "ram_gb": hw.get("total_ram_gb"),
                "gpu_offload": (hw.get("gpu") or {}).get("gpu_offload", False),
            },
            "installed_gemma_models": installed_summary,
            "installable_catalog": catalog_summary,
        },
        ensure_ascii=False,
    )

    models_to_try = [DEFAULT_GEMINI_ROUTER_MODEL]
    if DEFAULT_GEMINI_ROUTER_MODEL != "gemini-3.5-flash-lite":
        models_to_try.append("gemini-3.5-flash-lite")

    async with httpx.AsyncClient(timeout=10.0) as client:
        for gm in models_to_try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{gm}:generateContent?key={api_key}"
            body = {
                "contents": [{"role": "user", "parts": [{"text": f"{system_msg}\n\nINPUT:\n{user_payload}"}]}],
                "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
            }
            try:
                r = await client.post(url, json=body)
                if r.status_code != 200:
                    continue
                data = r.json()
                text = (
                    data.get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text", "")
                )
                parsed = json.loads(text)
                if parsed.get("recommended_model"):
                    parsed["engine"] = f"Gemini ({gm})"
                    return parsed
            except Exception:
                continue
    return None


async def recommend_model(
    prompt: str,
    installed_models: list[dict[str, Any]],
    caps_by_model: dict[str, dict[str, Any]],
    hw: dict[str, Any],
) -> dict[str, Any]:
    """Recommend the best Gemma model & tuning preset for the user's task."""
    ram_gb = float(hw.get("total_ram_gb") or 16.0)
    signals = _detect_task_signals(prompt)

    installed_names = {m["name"] for m in installed_models}
    installed_summary = [
        {
            "name": m["name"],
            "params": m.get("parameter_size", ""),
            "size_gb": round((m.get("size") or 0) / (1024 ** 3), 1),
            "caps": {
                k: bool((caps_by_model.get(m["name"]) or {}).get(k))
                for k in ("vision", "tools", "thinking", "audio")
            },
        }
        for m in installed_models
    ]
    catalog_summary = [
        {
            "tag": c["tag"],
            "name": c["name"],
            "size_gb": c["size_gb"],
            "capabilities": c["capabilities"],
        }
        for c in GEMMA_CATALOG
        if c["tag"] not in installed_names and f"{c['tag']}:latest" not in installed_names
    ]

    # 1. Try Gemini API if user configured a key
    api_key = get_gemini_key()
    if api_key and installed_models:
        gem = await _ask_gemini_router(api_key, prompt, installed_summary, catalog_summary, hw)
        if gem and gem.get("recommended_model") in installed_names:
            rec_name = gem["recommended_model"]
            return {
                "recommended_model": rec_name,
                "installed": True,
                "preset": gem.get("preset") or signals["preset"],
                "reason": gem.get("reason") or "Best match for your task and hardware.",
                "capabilities": caps_by_model.get(rec_name) or {},
                "install_suggestion": gem.get("install_suggestion"),
                "engine": gem.get("engine", "Gemini"),
            }

    # 2. Instant local hardware + capability scorer (zero API key required)
    best_installed: tuple[float, str, list[str]] | None = None
    for m in installed_models:
        mname = m["name"]
        caps = caps_by_model.get(mname) or {}
        size_gb = (m.get("size") or 0) / (1024 ** 3)
        sc, rs = _score_candidate(mname, caps, size_gb, signals, ram_gb)
        if best_installed is None or sc > best_installed[0]:
            best_installed = (sc, mname, rs)

    # Check if an uninstalled catalog Gemma model beats the best installed one significantly
    best_catalog: tuple[float, dict[str, Any], list[str]] | None = None
    for c in GEMMA_CATALOG:
        if c["tag"] in installed_names or f"{c['tag']}:latest" in installed_names:
            continue
        fake_caps = {
            "vision": "vision" in c["capabilities"],
            "tools": "tools" in c["capabilities"],
            "thinking": "thinking" in c["capabilities"],
            "audio": "audio" in c["capabilities"],
            "parameter_size": c["tag"],
        }
        sc, rs = _score_candidate(c["tag"], fake_caps, float(c["size_gb"]), signals, ram_gb)
        if best_catalog is None or sc > best_catalog[0]:
            best_catalog = (sc, c, rs)

    install_suggestion = None
    if best_catalog and (best_installed is None or best_catalog[0] >= best_installed[0] + 10.0):
        c_entry = best_catalog[1]
        c_reasons = ", ".join(best_catalog[2][:2]) or f"strong fit for this task ({c_entry['size']})"
        install_suggestion = {
            "tag": c_entry["tag"],
            "name": c_entry["name"],
            "size": c_entry["size"],
            "reason": f"{c_entry['name']} ({c_entry['size']}) — {c_reasons}.",
        }

    if best_installed:
        _, rec_name, rs = best_installed
        reason_str = (
            f"Best installed match: {', '.join(rs[:3])}."
            if rs
            else f"Best overall fit among your installed Gemma models for your {ram_gb:g} GB hardware."
        )
        return {
            "recommended_model": rec_name,
            "installed": True,
            "preset": signals["preset"],
            "reason": reason_str,
            "capabilities": caps_by_model.get(rec_name) or {},
            "install_suggestion": install_suggestion,
            "engine": "Local Smart Advisor",
        }

    # Fallback when zero Gemma models are installed yet
    fallback_tag = install_suggestion["tag"] if install_suggestion else "gemma4:e4b"
    return {
        "recommended_model": fallback_tag,
        "installed": False,
        "preset": signals["preset"],
        "reason": f"No local Gemma models installed yet — {fallback_tag} is the top fit for your {ram_gb:g} GB hardware.",
        "capabilities": {},
        "install_suggestion": install_suggestion or {"tag": fallback_tag, "name": "Gemma 4 E4B", "size": "9.6 GB", "reason": "Best all-around local Gemma."},
        "engine": "Local Smart Advisor",
    }
