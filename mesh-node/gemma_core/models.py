"""100% Gemma & Gemini Model Catalog + Quantized RAM Footprints."""
from __future__ import annotations

from typing import Any

ALLOWED_PREFIXES = ("gemma", "codegemma", "medgemma", "shieldgemma", "gemini")

GEMMA_MODEL_CATALOG: dict[str, dict[str, Any]] = {
    "gemma4:e2b": {"ram_gb": 3.4, "tier": "handheld", "recommended_ctx": 4096},
    "gemma4:e4b": {"ram_gb": 6.4, "tier": "workstation", "recommended_ctx": 8192},
    "gemma3:4b-it-q4_K_M": {"ram_gb": 3.6, "tier": "handheld", "recommended_ctx": 4096},
    "gemma3:12b-it-q4_K_M": {"ram_gb": 8.8, "tier": "workstation", "recommended_ctx": 8192},
    "gemma3:27b-it-q4_K_M": {"ram_gb": 18.5, "tier": "heavy", "recommended_ctx": 8192},
    "codegemma:7b": {"ram_gb": 5.8, "tier": "workstation", "recommended_ctx": 8192},
    "medgemma:4b": {"ram_gb": 3.6, "tier": "handheld", "recommended_ctx": 4096},
    "shieldgemma:2b": {"ram_gb": 2.1, "tier": "handheld", "recommended_ctx": 2048},
}


def is_allowed_gemma_model(model_name: str) -> bool:
    low = (model_name or "").strip().lower()
    return bool(low) and any(low.startswith(p) for p in ALLOWED_PREFIXES)


def estimate_ram_gb(model_name: str) -> float:
    low = (model_name or "").strip().lower()
    if low in GEMMA_MODEL_CATALOG:
        return float(GEMMA_MODEL_CATALOG[low]["ram_gb"])
    if "27b" in low:
        return 18.5
    if "12b" in low:
        return 8.8
    if "9b" in low or "7b" in low:
        return 6.2
    if "e4b" in low or "4b" in low:
        return 4.5
    if "e2b" in low or "2b" in low or "1b" in low:
        return 3.0
    return 4.5


def pick_handheld_fallback(installed_models: list[str] | None = None) -> str:
    installed = [m for m in (installed_models or []) if is_allowed_gemma_model(m)]
    for pref in ("gemma4:e2b", "gemma3:4b-it-q4_K_M", "shieldgemma:2b", "gemma4:e4b"):
        for m in installed:
            if m.lower().startswith(pref.split(":")[0]) and pref in m.lower():
                return m
    return installed[0] if installed else "gemma4:e2b"
