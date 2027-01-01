"""Gemma Studio v10.5.2 — OS-Neutral Battery & Power Optimizer.

Adapts telemetry polling intervals, recommended local-model keep_alive TTLs, and
background worker concurrency based on AC vs battery state across Linux, macOS, and Windows.
"""
from __future__ import annotations

import platform
import subprocess
from pathlib import Path
from typing import Any

PROFILES = {
    "eco": {
        "label": "Battery Saver",
        "poll_interval_s": 10.0,
        "ollama_keep_alive": "2m",
        "max_bg_workers": 1,
        "animations": False,
    },
    "balanced": {
        "label": "Balanced",
        "poll_interval_s": 4.0,
        "ollama_keep_alive": "5m",
        "max_bg_workers": 2,
        "animations": True,
    },
    "performance": {
        "label": "Performance",
        "poll_interval_s": 2.0,
        "ollama_keep_alive": "15m",
        "max_bg_workers": 4,
        "animations": True,
    },
}

_ACTIVE_OVERRIDE: str | None = None


def detect_power_source() -> dict[str, Any]:
    sys_name = platform.system().lower()
    on_ac: bool | None = None
    battery_pct: int | None = None

    if sys_name == "linux":
        ps_root = Path("/sys/class/power_supply")
        if ps_root.is_dir():
            for ps in sorted(ps_root.iterdir()):
                try:
                    t = (ps / "type").read_text(encoding="utf-8").strip().lower()
                    if t in ("mains", "usb") and (ps / "online").is_file():
                        if (ps / "online").read_text(encoding="utf-8").strip() == "1":
                            on_ac = True
                        elif on_ac is None:
                            on_ac = False
                    if t == "battery" and (ps / "capacity").is_file():
                        cap = (ps / "capacity").read_text(encoding="utf-8").strip()
                        if cap.isdigit():
                            battery_pct = int(cap)
                        st = (ps / "status").read_text(encoding="utf-8").strip().lower() if (ps / "status").is_file() else ""
                        if st in ("charging", "full"):
                            on_ac = True
                        elif st == "discharging" and on_ac is None:
                            on_ac = False
                except Exception:
                    continue
    elif sys_name == "darwin":
        try:
            out = subprocess.check_output(["pmset", "-g", "batt"], text=True, stderr=subprocess.DEVNULL, timeout=2)
            if "AC Power" in out:
                on_ac = True
            elif "Battery Power" in out:
                on_ac = False
            for tok in out.replace(";", " ").split():
                if tok.endswith("%") and tok[:-1].isdigit():
                    battery_pct = int(tok[:-1])
                    break
        except Exception:
            pass

    return {"on_ac": on_ac, "battery_pct": battery_pct}


def set_power_profile(profile: str) -> dict[str, Any]:
    global _ACTIVE_OVERRIDE
    p = str(profile or "auto").strip().lower()
    if p == "auto":
        _ACTIVE_OVERRIDE = None
    elif p in PROFILES:
        _ACTIVE_OVERRIDE = p
    else:
        return {"ok": False, "error": "invalid_profile", "valid": ["auto", *PROFILES.keys()]}
    return {"ok": True, **get_power_status()}


def get_power_status() -> dict[str, Any]:
    hw = detect_power_source()
    if _ACTIVE_OVERRIDE in PROFILES:
        active = _ACTIVE_OVERRIDE
        mode = "manual"
    else:
        mode = "auto"
        if hw["on_ac"] is False:
            active = "eco" if (hw["battery_pct"] is not None and hw["battery_pct"] <= 30) else "balanced"
        else:
            active = "performance" if hw["on_ac"] is True else "balanced"
    return {
        "ok": True,
        "mode": mode,
        "profile": active,
        "override": _ACTIVE_OVERRIDE,
        "on_ac": hw["on_ac"],
        "battery_pct": hw["battery_pct"],
        "settings": PROFILES[active],
        "profiles": {k: v["label"] for k, v in PROFILES.items()},
    }
