"""Gemma Suite v12.3.4 — Dynamic Inference CPU/GPU Governor (Quiet Idle -> Boost on Generate)."""
from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any

_STATE: dict[str, Any] = {
    "active_profile": "schedutil",
    "boost_count": 0,
    "last_boost_at": 0,
    "relax_delay_sec": 5.0,
    "writable_cpus": 0,
}
_TIMER: threading.Timer | None = None
_LOCK = threading.Lock()


def _apply_governor(target: str) -> int:
    changed = 0
    for p in Path("/sys/devices/system/cpu").glob("cpu*/cpufreq/scaling_governor"):
        try:
            if p.is_file():
                p.write_text(target, encoding="utf-8")
                changed += 1
        except Exception:
            pass
    return changed


def _relax_to_idle() -> None:
    with _LOCK:
        _apply_governor("schedutil")
        _STATE["active_profile"] = "schedutil"


def pulse_inference_governor(state: str = "active", relax_sec: float = 5.0) -> dict[str, Any]:
    global _TIMER
    st = (state or "active").strip().lower()
    with _LOCK:
        if _TIMER is not None:
            _TIMER.cancel()
            _TIMER = None
        if st == "active":
            changed = _apply_governor("performance")
            _STATE["active_profile"] = "performance"
            _STATE["boost_count"] += 1
            _STATE["last_boost_at"] = int(time.time())
            _STATE["writable_cpus"] = changed
            _STATE["relax_delay_sec"] = max(1.0, min(relax_sec, 30.0))
            _TIMER = threading.Timer(_STATE["relax_delay_sec"], _relax_to_idle)
            _TIMER.daemon = True
            _TIMER.start()
        else:
            changed = _apply_governor("schedutil")
            _STATE["active_profile"] = "schedutil"
            _STATE["writable_cpus"] = changed
    return {"ok": True, **_STATE}


def get_governor_status() -> dict[str, Any]:
    return {"ok": True, **_STATE}
