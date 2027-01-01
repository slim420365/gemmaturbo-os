#!/usr/bin/env python3
"""Gemma Suite v10.5.2 — AYN Thor Battery & Power Optimizer (Eco / Balanced / Turbo).

Tunes CPU scaling governor, fan curve pairing, display refresh rate, and USB autosuspend
while measuring live wattage draw (W) and estimated battery runtime (min).
All settings persist in unified ~/.config/gemma-thor/config.json.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path
from typing import Any

BASE = Path(__file__).resolve().parent
_cspec = importlib.util.spec_from_file_location("thor_config", str(BASE / "thor-config.py"))
thor_config = importlib.util.module_from_spec(_cspec)  # type: ignore[arg-type]
_cspec.loader.exec_module(thor_config)  # type: ignore[union-attr]

_fspec = importlib.util.spec_from_file_location("thor_fan", str(BASE / "thor-fan-control.py"))
thor_fan = importlib.util.module_from_spec(_fspec)  # type: ignore[arg-type]
_fspec.loader.exec_module(thor_fan)  # type: ignore[union-attr]

PS_ROOT = Path(os.environ.get("THOR_POWER_ROOT", "/sys/class/power_supply"))
CPU_ROOT = Path(os.environ.get("THOR_CPU_ROOT", "/sys/devices/system/cpu"))

PROFILES = {
    "eco": {"label": "Eco", "governor": "powersave", "refresh_hz": 60, "fan_mode": "whisper"},
    "balanced": {"label": "Balanced", "governor": "schedutil", "refresh_hz": 60, "fan_mode": "smart"},
    "performance": {"label": "Turbo", "governor": "performance", "refresh_hz": 120, "fan_mode": "max_cool"},
}


def _read_text(p: Path, default: str = "") -> str:
    try:
        return p.read_text(encoding="utf-8").strip()
    except Exception:
        return default


def read_battery() -> dict[str, Any]:
    pct: int | None = None
    charging = False
    watts: float | None = None
    energy_wh: float | None = None
    eta_min: int | None = None

    if PS_ROOT.is_dir():
        for ps in sorted(PS_ROOT.iterdir()):
            cap = _read_text(ps / "capacity")
            if cap.isdigit():
                pct = int(cap)
            st = _read_text(ps / "status").lower()
            if st in ("charging", "full"):
                charging = True
            pnow = _read_text(ps / "power_now")
            if pnow.isdigit() and int(pnow) > 0:
                watts = round(int(pnow) / 1_000_000.0, 2)
            else:
                vnow = _read_text(ps / "voltage_now")
                cnow = _read_text(ps / "current_now")
                if vnow.isdigit() and cnow.isdigit():
                    w = (int(vnow) * abs(int(cnow))) / 1e12
                    if w > 0.05:
                        watts = round(w, 2)
            enow = _read_text(ps / "energy_now")
            if enow.isdigit() and int(enow) > 0:
                energy_wh = round(int(enow) / 1_000_000.0, 2)
            elif pct is not None:
                # 6000 mAh @ 3.85 V nominal ≈ 23.1 Wh
                energy_wh = round(23.1 * (pct / 100.0), 2)

    if watts and watts > 0.3 and energy_wh is not None and not charging:
        eta_min = int(round((energy_wh / watts) * 60))

    return {
        "battery_pct": pct,
        "charging": charging,
        "power_watts": watts,
        "energy_wh": energy_wh,
        "eta_minutes": eta_min,
    }


def apply_power_profile(profile: str | None = None, persist: bool = True) -> dict[str, Any]:
    cfg = thor_config.load_config()
    chosen = (profile or cfg.get("power", {}).get("profile") or "balanced").strip().lower()
    if chosen not in PROFILES:
        chosen = "balanced"
    spec = PROFILES[chosen]

    if persist:
        thor_config.set_key("power.profile", chosen)
        thor_config.set_key("display.refresh_hz", spec["refresh_hz"])

    written: list[str] = []
    if CPU_ROOT.is_dir():
        for gov_p in sorted(CPU_ROOT.glob("cpu*/cpufreq/scaling_governor")):
            if os.access(gov_p, os.W_OK):
                try:
                    gov_p.write_text(spec["governor"], encoding="utf-8")
                    written.append(str(gov_p))
                except Exception:
                    pass

    fan_res = thor_fan.apply_fan_mode(spec["fan_mode"], persist=persist)

    return {
        "ok": True,
        "power_profile": chosen,
        "power_label": spec["label"],
        "governor_target": spec["governor"],
        "refresh_hz": spec["refresh_hz"],
        "fan_mode": spec["fan_mode"],
        "governor_written": len(written),
        "needs_root": len(written) == 0,
        "fan": fan_res,
        **read_battery(),
    }


def get_status() -> dict[str, Any]:
    cfg = thor_config.load_config()
    chosen = str(cfg.get("power", {}).get("profile") or "balanced")
    if chosen not in PROFILES:
        chosen = "balanced"
    return {
        "power_profile": chosen,
        "power_label": PROFILES[chosen]["label"],
        "power_profiles": [{"id": k, "label": v["label"]} for k, v in PROFILES.items()],
        **read_battery(),
    }


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "status"
    if arg == "status":
        print(json.dumps(get_status(), indent=2))
    elif arg in PROFILES:
        print(json.dumps(apply_power_profile(arg), indent=2))
    else:
        print("Usage: thor-power-manager.py {status|eco|balanced|performance}", file=sys.stderr)
        raise SystemExit(1)
