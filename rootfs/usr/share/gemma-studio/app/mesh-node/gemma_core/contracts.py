"""Single source of truth for Gemma Suite v12.3.4 / GemmaTurbo OS v4.3.4 / Gemma Bench v5.1.1."""
from __future__ import annotations

from typing import Any

SUITE_VERSIONS: dict[str, str] = {
    "gemma_suite": "12.3.4",
    "gemma_studio": "12.3.4",
    "gemmaturbo_os": "4.3.4",
    "gemma_bench": "5.1.1",
    "schema_version": "2.0",
}

PORTS: dict[str, int] = {
    "studio_http": 8420,
    "bottom_deck_http": 8428,
    "mesh_node_http": 8790,
    "ollama_http": 11434,
    "udp_discovery": 48420,
}

USB_NCM_DEFAULTS: dict[str, str] = {
    "handheld_ip": "10.88.0.2",
    "host_ip": "10.88.0.1",
}


def get_suite_contracts() -> dict[str, Any]:
    return {
        "ok": True,
        "versions": dict(SUITE_VERSIONS),
        "ports": dict(PORTS),
        "usb_ncm": dict(USB_NCM_DEFAULTS),
        "model_policy": "100% Gemma & Gemini only",
    }
