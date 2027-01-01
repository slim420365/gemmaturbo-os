#!/usr/bin/env python3
"""Gemma Suite v10.5.2 — AYN Thor 3-Mode Fan & Thermal Controller (Whisper / Smart / Max Cool).

Intuitive modes persisted in unified ~/.config/gemma-thor/config.json:
  - whisper  : Super quiet (30% PWM; automatic thermal safety override >= 85°C)
  - smart    : Adaptive auto curve (kernel pwm*_enable=2, or stepped curve <55/70/82°C)
  - max_cool : Maximum cooling (100% PWM / 255)

Honest reporting: if no writable /sys/class/hwmon/hwmon*/pwm* node is present, saves the
selected preference and returns applied=False with a clear reason rather than faking success.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path
from typing import Any

BASE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("thor_config", str(BASE / "thor-config.py"))
thor_config = importlib.util.module_from_spec(_spec)  # type: ignore[arg-type]
_spec.loader.exec_module(thor_config)  # type: ignore[union-attr]

HWMON_ROOT = Path(os.environ.get("THOR_HWMON_ROOT", "/sys/class/hwmon"))
THERMAL_ROOT = Path(os.environ.get("THOR_THERMAL_ROOT", "/sys/class/thermal"))

FAN_LABELS = {
    "whisper": "Whisper",
    "smart": "Smart",
    "max_cool": "Max Cool",
    "ai_cool": "AI Pre-Ramp",
}
VALID_MODES = tuple(FAN_LABELS.keys())


def _read_text(p: Path, default: str = "") -> str:
    try:
        return p.read_text(encoding="utf-8").strip()
    except Exception:
        return default


def read_thermals() -> dict[str, Any]:
    zones: list[dict[str, Any]] = []
    if THERMAL_ROOT.is_dir():
        for z in sorted(THERMAL_ROOT.glob("thermal_zone*")):
            raw = _read_text(z / "temp")
            try:
                val = int(raw)
            except Exception:
                continue
            c = val / 1000.0 if abs(val) > 200 else float(val)
            if 10.0 <= c <= 120.0:
                ztype = _read_text(z / "type", z.name)
                zones.append({"zone": z.name, "type": ztype, "temp_c": round(c, 1)})
    temps = [z["temp_c"] for z in zones]
    cpu_temp = max(temps) if temps else None
    avg_temp = round(sum(temps) / len(temps), 1) if temps else None
    if cpu_temp is None:
        state = "unknown"
    elif cpu_temp >= 90.0:
        state = "throttle"
    elif cpu_temp >= 80.0:
        state = "hot"
    elif cpu_temp >= 65.0:
        state = "warm"
    else:
        state = "cool"
    return {
        "cpu_temp_c": cpu_temp,
        "avg_temp_c": avg_temp,
        "thermal_state": state,
        "zones": zones,
    }


def _discover_pwms() -> list[dict[str, Any]]:
    nodes: list[dict[str, Any]] = []
    if not HWMON_ROOT.is_dir():
        return nodes
    for pwm in sorted(HWMON_ROOT.glob("hwmon*/pwm[0-9]")):
        en = pwm.parent / f"{pwm.name}_enable"
        rpm_path = pwm.parent / pwm.name.replace("pwm", "fan")
        rpm_input = pwm.parent / f"{rpm_path.name}_input"
        raw_pwm = _read_text(pwm)
        raw_rpm = _read_text(rpm_input)
        raw_en = _read_text(en)
        pwm_val = int(raw_pwm) if raw_pwm.isdigit() else None
        rpm_val = int(raw_rpm) if raw_rpm.isdigit() else None
        nodes.append({
            "path": str(pwm),
            "enable_path": str(en) if en.is_file() else None,
            "pwm": pwm_val,
            "pwm_pct": round(pwm_val * 100.0 / 255.0) if pwm_val is not None else None,
            "rpm": rpm_val,
            "enable_mode": int(raw_en) if raw_en.isdigit() else None,
            "writable": os.access(pwm, os.W_OK),
        })
    return nodes


def compute_target_pct(mode: str, temp_c: float | None) -> tuple[int, bool]:
    """Return (target_pct, safety_override)."""
    if mode == "max_cool":
        return 100, False
    if mode == "whisper":
        if temp_c is not None and temp_c >= 85.0:
            return 85, True
        return 30, False
    if mode == "ai_cool":
        # Active Cooling Pre-Ramp for sustained AI workloads (prevents X3 thermal throttling)
        if temp_c is None:
            return 55, False
        if temp_c >= 80.0:
            return 100, False
        if temp_c >= 72.0:
            return 90, False
        if temp_c >= 60.0:
            return 70, False
        if temp_c >= 50.0:
            return 45, False
        return 35, False
    # Smart adaptive curve
    if temp_c is None:
        return 50, False
    if temp_c >= 82.0:
        return 100, False
    if temp_c >= 70.0:
        return 75, False
    if temp_c >= 55.0:
        return 50, False
    return 30, False


def apply_fan_mode(mode: str | None = None, persist: bool = True) -> dict[str, Any]:
    cfg = thor_config.load_config()
    chosen = (mode or cfg.get("fan", {}).get("mode") or "smart").strip().lower()
    if chosen not in VALID_MODES:
        chosen = "smart"

    if persist:
        thor_config.set_key("fan.mode", chosen)

    th = read_thermals()
    target_pct, safety_override = compute_target_pct(chosen, th["cpu_temp_c"])
    pwm_target = int(round(max(25, min(100, target_pct)) * 2.55))
    nodes = _discover_pwms()

    written: list[str] = []
    errors: list[str] = []
    for n in nodes:
        pwm_p = Path(n["path"])
        en_p = Path(n["enable_path"]) if n["enable_path"] else None
        try:
            if chosen == "smart" and not safety_override and en_p is not None and os.access(en_p, os.W_OK):
                en_p.write_text("2", encoding="utf-8")
                written.append(str(en_p))
                continue
            if en_p is not None and os.access(en_p, os.W_OK):
                en_p.write_text("1", encoding="utf-8")
            if os.access(pwm_p, os.W_OK):
                pwm_p.write_text(str(pwm_target), encoding="utf-8")
                written.append(str(pwm_p))
        except Exception as e:
            errors.append(f"{pwm_p}: {e}")

    applied = len(written) > 0
    reason = ""
    if not nodes:
        reason = "no_pwm_sensor_exposed"
    elif not applied:
        reason = "needs_permission_or_udev_rule"

    return {
        "ok": True,
        "fan_mode": chosen,
        "fan_label": FAN_LABELS[chosen],
        "target_pct": target_pct,
        "pwm_target": pwm_target,
        "safety_override": safety_override,
        "applied": applied,
        "hw_writable": any(n["writable"] for n in nodes),
        "written": written,
        "reason": reason,
        "errors": errors,
        "thermals": th,
    }


def get_status() -> dict[str, Any]:
    cfg = thor_config.load_config()
    mode = str(cfg.get("fan", {}).get("mode") or "smart")
    if mode not in VALID_MODES:
        mode = "smart"
    th = read_thermals()
    nodes = _discover_pwms()
    target_pct, safety_override = compute_target_pct(mode, th["cpu_temp_c"])
    first_rpm = next((n["rpm"] for n in nodes if n["rpm"] is not None), None)
    first_pct = next((n["pwm_pct"] for n in nodes if n["pwm_pct"] is not None), None)
    return {
        "fan_mode": mode,
        "fan_label": FAN_LABELS[mode],
        "fan_modes": [{"id": k, "label": v} for k, v in FAN_LABELS.items()],
        "fan_rpm": first_rpm,
        "fan_pwm_pct": first_pct,
        "fan_target_pct": target_pct,
        "fan_safety_override": safety_override,
        "fan_hw_writable": any(n["writable"] for n in nodes),
        "fan_sensor_count": len(nodes),
        **th,
    }


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "status"
    if arg == "status":
        print(json.dumps(get_status(), indent=2))
    elif arg in VALID_MODES:
        persist = "--no-persist" not in sys.argv[2:]
        print(json.dumps(apply_fan_mode(arg, persist=persist), indent=2))
    elif arg == "apply":
        print(json.dumps(apply_fan_mode(None, persist=False), indent=2))
    else:
        print("Usage: thor-fan-control.py {status|whisper|smart|max_cool|apply}", file=sys.stderr)
        raise SystemExit(1)
