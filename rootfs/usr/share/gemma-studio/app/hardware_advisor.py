"""Cross-platform hardware scanner & intent-based initial setup recommender for Gemma Studio Installer/Updater."""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

INTENT_PROFILES: dict[str, dict[str, str]] = {
    "balanced": {
        "label": "Balanced Everyday",
        "desc": "Best mix of snappy chat speed and solid reasoning for daily use.",
    },
    "fast": {
        "label": "Fast Responses",
        "desc": "Lowest latency, smallest RAM footprint, ideal for quick Q&A and older hardware.",
    },
    "deep_think": {
        "label": "Deep Thinking & Research",
        "desc": "Larger context window and deeper reasoning for long analysis & overnight tasks.",
    },
    "cad_3d": {
        "label": "3D CAD & Engineering",
        "desc": "Tuned for OpenSCAD / STL geometry, math tolerances, and Smart Gemini verification.",
    },
    "coding": {
        "label": "Coding & Automation",
        "desc": "Extended context for multi-file scripts, debugging, and Deep Agent tool runs.",
    },
}


def scan_hardware() -> dict[str, Any]:
    """Quick, zero-dependency cross-platform CPU, RAM, and GPU/VRAM scan."""
    cores = os.cpu_count() or 2
    ram_gb = 8.0
    try:
        if sys.platform.startswith("linux") and Path("/proc/meminfo").exists():
            for ln in Path("/proc/meminfo").read_text(encoding="utf-8", errors="ignore").splitlines():
                if ln.startswith("MemTotal:"):
                    kb = int(ln.split()[1])
                    ram_gb = round(kb / (1024 * 1024), 1)
                    break
        elif sys.platform == "darwin":
            out = subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True, timeout=3).strip()
            ram_gb = round(int(out) / (1024 ** 3), 1)
        elif sys.platform == "win32":
            import ctypes
            class _MemStat(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]
            st = _MemStat()
            st.dwLength = ctypes.sizeof(_MemStat)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st))
            ram_gb = round(st.ullTotalPhys / (1024 ** 3), 1)
    except Exception:
        pass

    gpu_name = "CPU / Integrated"
    vram_gb = 0.0
    if shutil.which("nvidia-smi"):
        try:
            out = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                text=True, timeout=3,
            ).strip().splitlines()
            if out:
                parts = [p.strip() for p in out[0].split(",")]
                gpu_name = parts[0]
                if len(parts) > 1:
                    vram_gb = round(float(parts[1]) / 1024.0, 1)
        except Exception:
            pass
    elif sys.platform == "darwin" and platform.machine().lower() in ("arm64", "aarch64"):
        gpu_name = "Apple Silicon Unified GPU"
        vram_gb = round(ram_gb * 0.7, 1)

    return {
        "os": platform.system(),
        "arch": platform.machine(),
        "cpu_cores": cores,
        "ram_gb": ram_gb,
        "gpu_name": gpu_name,
        "vram_gb": vram_gb,
    }


def recommend_setup(hw: dict[str, Any], intent: str = "balanced") -> dict[str, Any]:
    """Recommend optimal fast model, deep-think model, and context size for the scanned hardware & intent."""
    ram = float(hw.get("ram_gb") or 8.0)
    vram = float(hw.get("vram_gb") or 0.0)
    eff_mem = max(ram, vram)
    key = intent if intent in INTENT_PROFILES else "balanced"

    if eff_mem >= 28:
        fast_m, deep_m, base_ctx = "gemma3:4b", "gemma3:27b", 16384
    elif eff_mem >= 15:
        fast_m, deep_m, base_ctx = "gemma3:4b", "gemma3:12b", 8192
    elif eff_mem >= 7:
        fast_m, deep_m, base_ctx = "gemma3:1b", "gemma3:4b", 4096
    else:
        fast_m, deep_m, base_ctx = "gemma3:1b", "gemma3:1b", 2048

    ctx = base_ctx
    temp = 0.4
    if key == "fast":
        ctx = max(2048, base_ctx // 2)
        default_m = fast_m
        temp = 0.3
    elif key == "deep_think":
        ctx = min(32768, base_ctx * 2) if eff_mem >= 15 else base_ctx
        default_m = deep_m
        temp = 0.5
    elif key == "cad_3d":
        ctx = max(4096, base_ctx)
        default_m = deep_m if eff_mem >= 12 else fast_m
        temp = 0.15
    elif key == "coding":
        ctx = min(32768, max(8192, base_ctx)) if eff_mem >= 15 else base_ctx
        default_m = deep_m
        temp = 0.2
    else:
        default_m = fast_m if eff_mem < 15 else deep_m
        temp = 0.4

    return {
        "intent": key,
        "intent_label": INTENT_PROFILES[key]["label"],
        "hardware": hw,
        "fast_model": fast_m,
        "deep_think_model": deep_m,
        "default_model": default_m,
        "recommended_ctx": ctx,
        "temperature": temp,
        "keep_alive": "-1",
        "auto_verify_hint": key in ("cad_3d", "coding", "deep_think"),
    }


def save_initial_setup(rec: dict[str, Any]) -> Path:
    cfg_dir = Path.home() / ".gemma-studio"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    out = cfg_dir / "initial_setup.json"
    out.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
    return out


def _load_sleep_mod():
    try:
        from backend import sleep_inhibitor
        return sleep_inhibitor
    except Exception:
        import importlib.util
        mod_path = Path(__file__).resolve().parent / "backend" / "sleep_inhibitor.py"
        if mod_path.exists():
            spec = importlib.util.spec_from_file_location("sleep_inhibitor_standalone", mod_path)
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                return mod
    return None


def check_overnight_readiness() -> dict[str, Any]:
    mod = _load_sleep_mod()
    if mod is not None:
        return mod.check_overnight_readiness()
    return {
        "status": "yellow",
        "headline": "Check Power Settings",
        "detail": "Could not inspect OS sleep settings automatically. Set plugged-in sleep to Never for overnight runs.",
        "fix_supported": False,
        "os_gui_path": "System Power Settings → Plugged-in Sleep: Never",
        "keep_alive_default": -1,
    }


def apply_overnight_fix() -> dict[str, Any]:
    mod = _load_sleep_mod()
    if mod is not None:
        return mod.apply_overnight_fix()
    return {"ok": False, "fallback": "open_settings", "message": "Open Power Settings manually."}


def open_power_settings() -> dict[str, Any]:
    mod = _load_sleep_mod()
    if mod is not None:
        return mod.open_power_settings()
    return {"ok": False, "message": "Open your OS Power Settings and set Plugged-in Sleep to Never."}
