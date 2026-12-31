#!/usr/bin/env python3
"""GemmaTurbo OS v4.3.4 — Headless Clamshell Accelerator Thermal & Battery Watchdog.

Runs under `systemd-inhibit --what=handle-lid-switch:sleep:idle` while the lid is closed:
  - Monitors SoC thermal zones (caps/alerts above 78C)
  - Monitors battery % when unplugged (cleanly exits below 20% floor)
  - Writes live JSON telemetry to /tmp/gemmaturbo-accelerator.json for Wake-on-Lid & Studio 12
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import time
from pathlib import Path

STATE_JSON = Path("/tmp/gemmaturbo-accelerator.json")
MAX_SOC_TEMP_C = float(os.environ.get("GEMMA_CLAMSHELL_MAX_TEMP", "78"))
MIN_BATT_PCT = int(os.environ.get("GEMMA_CLAMSHELL_MIN_BATT", "20"))
QUIET_START_HOUR = int(os.environ.get("GEMMA_QUIET_START_HOUR", "23"))
QUIET_END_HOUR = int(os.environ.get("GEMMA_QUIET_END_HOUR", "7"))
BATT_CAP_ALERT_PCT = int(os.environ.get("GEMMA_BATT_CAP_ALERT", "85"))
RUNNING = True


def _stop(*_args) -> None:
    global RUNNING
    RUNNING = False


def read_soc_temp_c() -> float | None:
    temps: list[float] = []
    for p in Path("/sys/class/thermal").glob("thermal_zone*/temp"):
        try:
            v = float(p.read_text().strip())
            c = v / 1000.0 if v > 200 else v
            if 10.0 <= c <= 120.0:
                temps.append(c)
        except Exception:
            pass
    return round(max(temps), 1) if temps else None


def read_battery() -> tuple[int | None, bool]:
    pct = None
    on_ac = False
    for p in Path("/sys/class/power_supply").glob("*/capacity"):
        try:
            pct = int(p.read_text().strip())
            break
        except Exception:
            pass
    for p in Path("/sys/class/power_supply").glob("*/online"):
        try:
            if p.read_text().strip() == "1":
                on_ac = True
                break
        except Exception:
            pass
    return pct, on_ac


def read_ram_free_gb() -> tuple[float, float]:
    mem_total = 0.0
    mem_avail = 0.0
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                mem_total = int(line.split()[1]) / (1024 * 1024)
            elif line.startswith("MemAvailable:"):
                mem_avail = int(line.split()[1]) / (1024 * 1024)
    except Exception:
        pass
    return round(mem_avail, 2), round(mem_total, 2)


def main() -> int:
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    started = time.time()
    while RUNNING:
        temp = read_soc_temp_c()
        batt, on_ac = read_battery()
        ram_free, ram_total = read_ram_free_gb()
        throttled = bool(temp is not None and temp >= MAX_SOC_TEMP_C)
        hour_now = time.localtime().tm_hour
        in_quiet_window = (hour_now >= QUIET_START_HOUR or hour_now < QUIET_END_HOUR)
        fan_profile = "max_cool" if throttled else ("whisper" if in_quiet_window else "balanced")
        battery_cap_alert = bool(on_ac and batt is not None and batt >= BATT_CAP_ALERT_PCT)

        payload = {
            "version": "4.3.4",
            "mode": "accelerator",
            "lid_inhibited": True,
            "uptime_sec": int(time.time() - started),
            "soc_temp_c": temp,
            "thermal_guard_active": throttled,
            "quiet_window_active": in_quiet_window,
            "fan_profile": fan_profile,
            "battery_cap_alert": battery_cap_alert,
            "battery_cap_threshold_pct": BATT_CAP_ALERT_PCT,
            "max_temp_c": MAX_SOC_TEMP_C,
            "battery_pct": batt,
            "on_ac": on_ac,
            "min_battery_pct": MIN_BATT_PCT,
            "ram_free_gb": ram_free,
            "ram_total_gb": ram_total,
            "ollama_port": 11434,
            "mesh_port": 8790,
        }
        try:
            STATE_JSON.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except Exception:
            pass

        # Unplugged battery safety cutoff -> cleanly return to Game/Sleep
        if (not on_ac) and (batt is not None) and (batt <= MIN_BATT_PCT):
            ctl = Path.home() / ".local/share/gemma-node/arm64-os/gemmaturbo-ctl.sh"
            if ctl.is_file():
                subprocess.Popen(["sh", str(ctl), "game"])
            break

        time.sleep(3.0)
    try:
        STATE_JSON.unlink(missing_ok=True)
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
