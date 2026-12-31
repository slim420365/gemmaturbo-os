"""Gemma Suite v12.3.4 — Unified Shared Core & Contract Schema."""
from .contracts import SUITE_VERSIONS, get_suite_contracts
from .models import GEMMA_MODEL_CATALOG, estimate_ram_gb, is_allowed_gemma_model, pick_handheld_fallback
from .calibration import compute_calibration_profile, preflight_model_check

__all__ = [
    "SUITE_VERSIONS",
    "get_suite_contracts",
    "GEMMA_MODEL_CATALOG",
    "estimate_ram_gb",
    "is_allowed_gemma_model",
    "pick_handheld_fallback",
    "compute_calibration_profile",
    "preflight_model_check",
]
