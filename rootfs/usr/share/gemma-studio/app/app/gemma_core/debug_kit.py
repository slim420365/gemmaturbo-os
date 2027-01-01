"""
gemma_core.debug_kit — Unified Core Debug & Diagnostics Engine (Gemma Suite v12.12.0)

Single zero-dependency Python standard-library engine shared byte-for-byte by:
  - Gemma Studio v12.12.0  (via backend/debug_recorder.py facade)
  - Gemma Bench  v5.4.0   (via core/universal_debug.py facade)
  - GemmaTurbo OS v5.5.0  (AYN Thor bootc edition)

Capabilities:
  1. 4 Privacy-Tiered Capture Modes (logs_only, audio_only, screen_only, screen_and_mic)
  2. Full Startup-to-Now Service Logs + Secret Auto-Redaction
  3. Universal Target Software & Hardware Diagnostics (live process/service/Flatpak discovery,
     1.5s telemetry sampler, anomaly detection, dmesg/coredumpctl/custom log capture)
  4. Opt-In 60-Second Rolling Replay Buffer (OFF by default — zero RAM/CPU overhead)
  5. 1-Click Mesh-Wide Debug Bundle Collector (iMac, AYN Thor, all reachable Tailscale/LAN peers)
  6. Known-Good Baseline Snapshot & Diffing (`00_diff_from_baseline.txt` auto-included in bundles)
"""
from __future__ import annotations

import base64
import collections
import concurrent.futures
import csv
import io
import json
import os
import platform
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

PRIVACY_LEVELS: dict[str, dict[str, Any]] = {
    "logs_only": {
        "id": "logs_only",
        "label": "Logs + Telemetry Only (No Recording)",
        "desc": "Zero video or audio. Exports hardware profile, baseline diff, live telemetry, logs & description.",
        "screen": False,
        "mic": False,
    },
    "audio_only": {
        "id": "audio_only",
        "label": "Voice Note + Logs (Mic Only)",
        "desc": "Records microphone narration alongside telemetry & logs (no screen capture).",
        "screen": False,
        "mic": True,
    },
    "screen_only": {
        "id": "screen_only",
        "label": "Screen Only + Logs (No Mic)",
        "desc": "Silent screen capture + telemetry & logs (microphone disabled).",
        "screen": True,
        "mic": False,
    },
    "screen_and_mic": {
        "id": "screen_and_mic",
        "label": "Screen + Mic + Logs (Full Walkthrough)",
        "desc": "Full narrated screen capture + live hardware/software telemetry & logs.",
        "screen": True,
        "mic": True,
    },
}

_SECRET_PATTERNS = [
    (re.compile(r"AIza[0-9A-Za-z_\-]{18,}"), "[REDACTED_GOOGLE_KEY]"),
    (re.compile(r"sk-[0-9A-Za-z_\-]{16,}"), "[REDACTED_API_KEY]"),
    (re.compile(r"gh[pousr]_[0-9A-Za-z_]{20,}"), "[REDACTED_GH_TOKEN]"),
    (re.compile(r"tskey-[0-9A-Za-z_\-]{16,}"), "[REDACTED_TS_KEY]"),
    (re.compile(r"(?i)(api[_-]?key|token|password|secret|authorization)\s*[:=]\s*['\"]?([^\s'\",;]{8,})"), r"\1=[REDACTED]"),
]

_LOCK = threading.Lock()
_REC_STATE: dict[str, Any] = {
    "recording": False,
    "session_id": "",
    "started_at": 0.0,
    "privacy_level": "logs_only",
    "backend": "",
    "media_path": "",
    "proc": None,
    "target": {
        "mode": "self",
        "app_name": "",
        "pid": 0,
        "service": "",
        "custom_log_path": "",
        "include_dmesg": True,
        "include_coredumps": True,
    },
    "title": "",
    "description": "",
    "telemetry_samples": [],
    "anomalies": [],
    "monitor_stop": None,
    "monitor_thread": None,
    "last_bundle_path": "",
    "last_bundle_name": "",
    "last_ai_summary": "",
}

_REPLAY_LOCK = threading.Lock()
_REPLAY_STATE: dict[str, Any] = {
    "active": False,
    "started_at": 0.0,
    "level": "logs_only",
    "backend": "",
    "seg_dir": "",
    "proc": None,
    "stop_ev": None,
    "thread": None,
    "telemetry_ring": collections.deque(maxlen=40),
    "anomalies": collections.deque(maxlen=60),
    "target": {},
    "last_bundle_name": "",
    "last_bundle_path": "",
}

_PREV_CPU_TIMES: tuple[int, int] | None = None


def redact_secrets(text: Any) -> str:
    s = str(text or "")
    for pat, repl in _SECRET_PATTERNS:
        s = pat.sub(repl, s)
    return s


def get_output_dir() -> Path:
    d = Path.home() / "Downloads"
    try:
        d.mkdir(parents=True, exist_ok=True)
        return d
    except Exception:
        fb = Path(tempfile.gettempdir()) / "gemma-debug-bundles"
        fb.mkdir(parents=True, exist_ok=True)
        return fb


def get_baseline_dir() -> Path:
    d = Path.home() / ".gemma-bench" / "baselines"
    try:
        d.mkdir(parents=True, exist_ok=True)
        return d
    except Exception:
        fb = Path(tempfile.gettempdir()) / "gemma-baselines"
        fb.mkdir(parents=True, exist_ok=True)
        return fb


def _run_cmd(cmd: list[str], timeout: float = 5.0) -> str:
    try:
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout, errors="replace")
        return (r.stdout or "").strip()
    except Exception:
        return ""


def _read_text(path: str | Path, max_bytes: int = 32768) -> str:
    try:
        p = Path(path)
        if not p.is_file():
            return ""
        data = p.read_bytes()
        if len(data) > max_bytes:
            data = data[-max_bytes:]
        return data.decode("utf-8", errors="replace").strip()
    except Exception:
        return ""


def _normalize_level(level: str | None, mic: bool = True) -> str:
    if level in PRIVACY_LEVELS:
        return str(level)
    return "screen_and_mic" if mic else "screen_only"


# ---------------------------------------------------------------------------
# 1. Capture Backend Detection & Target Software Discovery
# ---------------------------------------------------------------------------
def detect_capture_backends() -> dict[str, Any]:
    sys_name = platform.system().lower()
    is_wayland = bool(os.environ.get("WAYLAND_DISPLAY")) or os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland"
    is_x11 = bool(os.environ.get("DISPLAY"))
    wf = shutil.which("wf-recorder")
    ff = shutil.which("ffmpeg")
    screen_backend = "browser"
    if sys_name == "linux":
        if is_wayland and wf:
            screen_backend = "wf-recorder"
        elif is_x11 and ff:
            screen_backend = "ffmpeg-x11"
    elif sys_name == "windows" and ff:
        screen_backend = "ffmpeg-gdigrab"
    elif sys_name == "darwin" and ff:
        screen_backend = "ffmpeg-avfoundation"
    return {
        "os": sys_name,
        "session_type": "wayland" if is_wayland else ("x11" if is_x11 else sys_name),
        "screen_backend": screen_backend,
        "audio_backend": "ffmpeg-audio" if ff else "browser",
        "has_wf_recorder": bool(wf),
        "has_ffmpeg": bool(ff),
    }


def detect_available_backends() -> list[str]:
    b = detect_capture_backends()
    out = []
    if b["screen_backend"] != "browser":
        out.append(b["screen_backend"])
    if b["audio_backend"] != "browser":
        out.append(b["audio_backend"])
    out.append("browser")
    return out


def discover_targets(limit: int = 60) -> dict[str, Any]:
    sys_name = platform.system().lower()
    processes: list[dict[str, Any]] = []
    services: list[dict[str, Any]] = []
    flatpaks: list[str] = []

    if sys_name in ("linux", "darwin"):
        out = _run_cmd(["ps", "-eo", "pid,pcpu,pmem,rss,stat,comm,args", "--sort=-pcpu"], timeout=4.0)
        if not out:
            out = _run_cmd(["ps", "-axo", "pid,pcpu,pmem,rss,stat,comm,args"], timeout=4.0)
        for line in (out.splitlines()[1:] if out else []):
            parts = line.strip().split(None, 6)
            if len(parts) < 6:
                continue
            try:
                pid, cpu, mem = int(parts[0]), float(parts[1]), float(parts[2])
                rss_mb = round(int(parts[3]) / 1024.0, 1)
                state, comm = parts[4], parts[5]
                cmdline = parts[6] if len(parts) > 6 else comm
            except Exception:
                continue
            processes.append({"pid": pid, "name": comm, "cpu_pct": cpu, "mem_pct": mem, "rss_mb": rss_mb, "state": state, "cmd": cmdline[:140]})
            if len(processes) >= limit:
                break

        if sys_name == "linux" and shutil.which("systemctl"):
            for scope_flag, scope_name in (("--user", "user"), ("--system", "system")):
                u_out = _run_cmd(["systemctl", scope_flag, "list-units", "--type=service", "--no-pager", "--no-legend"], timeout=4.0)
                for line in u_out.splitlines():
                    p = line.strip().split(None, 4)
                    if len(p) >= 4:
                        unit = p[0].lstrip("●").strip()
                        if p[2] in ("failed", "activating") or len(services) < 40:
                            services.append({"unit": unit, "scope": scope_name, "active": p[2], "sub": p[3], "desc": p[4][:90] if len(p) > 4 else ""})
            services.sort(key=lambda s: (0 if s["active"] == "failed" else 1, s["scope"], s["unit"]))
            services = services[:45]

        if sys_name == "linux" and shutil.which("flatpak"):
            fp_out = _run_cmd(["flatpak", "ps", "--columns=application,pid"], timeout=3.0)
            flatpaks = [l.strip() for l in fp_out.splitlines() if l.strip()]

    return {"ok": True, "os": sys_name, "processes": processes, "services": services, "flatpaks": flatpaks}


# ---------------------------------------------------------------------------
# 2. Real-Time Hardware + Target Process Telemetry Sampler
# ---------------------------------------------------------------------------
def _sample_cpu_percent() -> float:
    global _PREV_CPU_TIMES
    if platform.system().lower() == "linux":
        try:
            nums = [int(x) for x in Path("/proc/stat").read_text(encoding="utf-8").splitlines()[0].split()[1:9]]
            idle, total = nums[3] + nums[4], sum(nums)
            if _PREV_CPU_TIMES is not None:
                d_total = max(1, total - _PREV_CPU_TIMES[1])
                d_idle = max(0, idle - _PREV_CPU_TIMES[0])
                _PREV_CPU_TIMES = (idle, total)
                return round(100.0 * (1.0 - d_idle / d_total), 1)
            _PREV_CPU_TIMES = (idle, total)
        except Exception:
            pass
    try:
        return round(min(100.0, (os.getloadavg()[0] / max(1, os.cpu_count() or 1)) * 100.0), 1)
    except Exception:
        return 0.0


def _sample_memory() -> dict[str, Any]:
    if platform.system().lower() == "linux":
        try:
            kv = {}
            for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
                p = line.split(":")
                if len(p) == 2:
                    kv[p[0].strip()] = int(p[1].strip().split()[0])
            tot = round(kv.get("MemTotal", 0) / (1024 * 1024), 2)
            av = round(kv.get("MemAvailable", 0) / (1024 * 1024), 2)
            used = round(max(0.0, tot - av), 2)
            swap_t = round(kv.get("SwapTotal", 0) / (1024 * 1024), 2)
            swap_u = round(max(0.0, swap_t - kv.get("SwapFree", 0) / (1024 * 1024)), 2)
            return {"total_gb": tot, "avail_gb": av, "used_gb": used, "used_pct": round((used / tot) * 100.0, 1) if tot > 0 else 0.0, "swap_total_gb": swap_t, "swap_used_gb": swap_u}
        except Exception:
            pass
    return {"total_gb": 0.0, "avail_gb": 0.0, "used_gb": 0.0, "used_pct": 0.0, "swap_total_gb": 0.0, "swap_used_gb": 0.0}


def _sample_thermals_and_gpu() -> dict[str, Any]:
    temps: list[float] = []
    gpu_busy = None
    gpu_temp = None
    if platform.system().lower() == "linux":
        for tz in sorted(Path("/sys/class/thermal").glob("thermal_zone*/temp")):
            try:
                val = int(tz.read_text(encoding="utf-8").strip())
                c = val / 1000.0 if val > 200 else float(val)
                if 5.0 < c < 130.0:
                    temps.append(round(c, 1))
            except Exception:
                pass
        for busy in sorted(Path("/sys/class/drm").glob("card*/device/gpu_busy_percent")):
            try:
                gpu_busy = int(busy.read_text(encoding="utf-8").strip())
                break
            except Exception:
                pass
    if shutil.which("nvidia-smi"):
        nv = _run_cmd(["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu", "--format=csv,noheader,nounits"], timeout=2.0)
        if nv:
            parts = [x.strip() for x in nv.splitlines()[0].split(",")]
            if len(parts) >= 2:
                try:
                    gpu_busy, gpu_temp = int(parts[0]), float(parts[1])
                    temps.append(gpu_temp)
                except Exception:
                    pass
    return {"max_temp_c": max(temps) if temps else None, "gpu_busy_pct": gpu_busy, "gpu_temp_c": gpu_temp}


def _sample_target_process(app_name: str = "", pid: int = 0) -> dict[str, Any]:
    if not app_name and not pid:
        return {"attached": False}
    matched: list[dict[str, Any]] = []
    if platform.system().lower() in ("linux", "darwin"):
        out = _run_cmd(["ps", "-eo", "pid,pcpu,pmem,rss,stat,comm"], timeout=2.5)
        for line in out.splitlines()[1:]:
            parts = line.strip().split(None, 5)
            if len(parts) < 6:
                continue
            try:
                p_pid, p_cpu, p_mem = int(parts[0]), float(parts[1]), float(parts[2])
                p_rss, p_stat, p_comm = round(int(parts[3]) / 1024.0, 1), parts[4], parts[5]
            except Exception:
                continue
            if (pid and p_pid == pid) or (app_name and app_name.lower() in p_comm.lower()):
                matched.append({"pid": p_pid, "name": p_comm, "cpu_pct": p_cpu, "mem_pct": p_mem, "rss_mb": p_rss, "state": p_stat})
    if not matched:
        return {"attached": True, "alive": False, "app_name": app_name, "pid": pid, "proc_count": 0, "total_cpu_pct": 0.0, "total_rss_mb": 0.0, "states": []}
    return {
        "attached": True, "alive": True, "app_name": app_name or matched[0]["name"], "pid": pid or matched[0]["pid"],
        "proc_count": len(matched), "total_cpu_pct": round(sum(m["cpu_pct"] for m in matched), 1),
        "total_rss_mb": round(sum(m["rss_mb"] for m in matched), 1),
        "states": sorted(set(m["state"] for m in matched)), "processes": matched[:8],
    }


def collect_live_telemetry(target: dict[str, Any] | None = None) -> dict[str, Any]:
    t_cfg = target or {}
    cpu_pct = _sample_cpu_percent()
    mem = _sample_memory()
    therm = _sample_thermals_and_gpu()
    disk = shutil.disk_usage(str(Path.home()))
    disk_free_gb = round(disk.free / (1024 ** 3), 2)
    disk_used_pct = round((disk.used / max(1, disk.total)) * 100.0, 1)
    load_avg = list(os.getloadavg()) if hasattr(os, "getloadavg") else [0.0, 0.0, 0.0]
    target_snap = _sample_target_process(str(t_cfg.get("app_name") or ""), int(t_cfg.get("pid") or 0))

    anomalies: list[str] = []
    if cpu_pct >= 92.0:
        anomalies.append(f"HIGH_CPU ({cpu_pct}%)")
    if mem["total_gb"] > 0 and mem["used_pct"] >= 90.0:
        anomalies.append(f"HIGH_RAM ({mem['used_pct']}%, {mem['avail_gb']} GB free)")
    if therm["max_temp_c"] is not None and therm["max_temp_c"] >= 85.0:
        anomalies.append(f"THERMAL_HIGH ({therm['max_temp_c']}C)")
    if disk_used_pct >= 95.0:
        anomalies.append(f"DISK_NEAR_FULL ({disk_used_pct}% used)")
    if target_snap.get("attached"):
        if not target_snap.get("alive"):
            anomalies.append(f"TARGET_NOT_RUNNING ({target_snap.get('app_name') or target_snap.get('pid')})")
        elif any("Z" in s for s in target_snap.get("states", [])):
            anomalies.append("TARGET_ZOMBIE_PROCESS")
        elif any("D" in s for s in target_snap.get("states", [])):
            anomalies.append("TARGET_IO_WAIT_HANG (D-state)")

    return {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "epoch": round(time.time(), 2),
        "cpu_pct": cpu_pct, "load_1m": round(load_avg[0], 2),
        "ram_used_pct": mem["used_pct"], "ram_avail_gb": mem["avail_gb"], "ram_total_gb": mem["total_gb"],
        "swap_used_gb": mem["swap_used_gb"], "max_temp_c": therm["max_temp_c"], "gpu_busy_pct": therm["gpu_busy_pct"],
        "disk_free_gb": disk_free_gb, "disk_used_pct": disk_used_pct, "target": target_snap, "anomalies": anomalies,
    }


# ---------------------------------------------------------------------------
# 3. OPTION #4: Known-Good Baseline Snapshot & Diff Engine
# ---------------------------------------------------------------------------
def _capture_system_state_dict() -> dict[str, Any]:
    """Capture a structured, diff-friendly snapshot of the machine's OS, kernel,
    GPU/drivers, key packages, failed/active systemd units, display, audio, RAM & disk."""
    sys_name = platform.system().lower()
    mem = _sample_memory()
    disk = shutil.disk_usage(str(Path.home()))
    key_pkgs: dict[str, str] = {}
    failed_units: list[str] = []
    gpu_summary = ""
    vulkan_summary = ""
    audio_summary = ""

    if sys_name == "linux":
        # Check key driver/runtime packages via rpm or dpkg
        pkg_names = ["mesa-vulkan-drivers", "mesa-dri-drivers", "pipewire", "wireplumber", "kernel", "ollama", "flatpak", "tailscale", "webkit2gtk4.1", "python3"]
        if shutil.which("rpm"):
            for pn in pkg_names:
                v = _run_cmd(["rpm", "-q", pn], timeout=2.0)
                if v and "not installed" not in v.lower():
                    key_pkgs[pn] = v.splitlines()[0]
        elif shutil.which("dpkg-query"):
            for pn in pkg_names:
                v = _run_cmd(["dpkg-query", "-W", "-f=${Version}", pn], timeout=2.0)
                if v and "no packages found" not in v.lower():
                    key_pkgs[pn] = v.splitlines()[0]

        if shutil.which("systemctl"):
            for flag, prefix in (("--system", "sys:"), ("--user", "usr:")):
                f_out = _run_cmd(["systemctl", flag, "--failed", "--no-pager", "--no-legend"], timeout=3.0)
                for line in f_out.splitlines():
                    p = line.strip().split()
                    if p:
                        failed_units.append(prefix + p[0].lstrip("●"))

        if shutil.which("lspci"):
            gpu_lines = [l for l in _run_cmd(["lspci", "-nnk"], timeout=3.0).splitlines() if any(k in l for k in ("VGA", "3D", "Display", "Kernel driver in use"))]
            gpu_summary = " | ".join(gpu_lines[:8])
        if shutil.which("vulkaninfo"):
            vk = _run_cmd(["vulkaninfo", "--summary"], timeout=3.0)
            vk_lines = [l.strip() for l in vk.splitlines() if any(k in l for k in ("deviceName", "driverVersion", "driverInfo", "apiVersion"))]
            vulkan_summary = " | ".join(vk_lines[:6])
        if shutil.which("wpctl"):
            wp = _run_cmd(["wpctl", "status"], timeout=2.5)
            au_lines = [l.strip() for l in wp.splitlines() if "*" in l][:4]
            audio_summary = " | ".join(au_lines)

    return {
        "schema": "gemma-known-good-baseline/v1",
        "captured_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "hostname": socket.gethostname(),
        "os": platform.system(),
        "kernel": platform.release(),
        "arch": platform.machine(),
        "session_type": os.environ.get("XDG_SESSION_TYPE", "unknown"),
        "desktop": os.environ.get("XDG_CURRENT_DESKTOP", "unknown"),
        "python": sys.version.split()[0],
        "ram_total_gb": mem["total_gb"],
        "disk_free_gb": round(disk.free / (1024 ** 3), 2),
        "gpu_summary": gpu_summary,
        "vulkan_summary": vulkan_summary,
        "audio_summary": audio_summary,
        "failed_units": sorted(set(failed_units)),
        "key_packages": key_pkgs,
    }


def save_known_good_baseline(label: str = "Known-Good Baseline", notes: str = "") -> dict[str, Any]:
    state = _capture_system_state_dict()
    state["label"] = label.strip() or "Known-Good Baseline"
    state["notes"] = notes.strip()
    bdir = get_baseline_dir()
    latest_path = bdir / "known_good_baseline.json"
    stamp_path = bdir / f"baseline-{time.strftime('%Y%m%d-%H%M%S')}.json"
    raw = json.dumps(state, indent=2) + "\n"
    latest_path.write_text(raw, encoding="utf-8")
    stamp_path.write_text(raw, encoding="utf-8")
    return {
        "ok": True,
        "path": str(latest_path),
        "captured_at": state["captured_at"],
        "label": state["label"],
        "package_count": len(state["key_packages"]),
        "failed_units_at_baseline": len(state["failed_units"]),
    }


def get_baseline_status() -> dict[str, Any]:
    latest_path = get_baseline_dir() / "known_good_baseline.json"
    if not latest_path.is_file():
        return {"ok": True, "exists": False}
    try:
        data = json.loads(latest_path.read_text(encoding="utf-8"))
        return {
            "ok": True,
            "exists": True,
            "path": str(latest_path),
            "label": data.get("label", "Known-Good Baseline"),
            "captured_at": data.get("captured_at", ""),
            "kernel": data.get("kernel", ""),
            "package_count": len(data.get("key_packages") or {}),
        }
    except Exception as exc:
        return {"ok": False, "exists": False, "error": str(exc)}


def diff_against_baseline(current_override: dict[str, Any] | None = None) -> dict[str, Any]:
    """Compare current live system state against the saved Known-Good Baseline."""
    latest_path = get_baseline_dir() / "known_good_baseline.json"
    if not latest_path.is_file():
        return {
            "ok": False,
            "has_baseline": False,
            "changes": [],
            "diff_text": "No Known-Good Baseline saved yet. Click 'Save Known-Good Baseline' when the system is healthy.\n",
        }
    base = json.loads(latest_path.read_text(encoding="utf-8"))
    curr = current_override if current_override is not None else _capture_system_state_dict()
    changes: list[str] = []

    for field, nice in (
        ("kernel", "Kernel Version"),
        ("session_type", "Display Session"),
        ("desktop", "Desktop Environment"),
        ("gpu_summary", "GPU / Kernel Driver"),
        ("vulkan_summary", "Vulkan Driver"),
        ("audio_summary", "Default Audio Route"),
    ):
        old_v, new_v = str(base.get(field) or ""), str(curr.get(field) or "")
        if old_v != new_v:
            changes.append(f"[CHANGED] {nice}:\n    Baseline: {old_v or '(empty)'}\n    Current : {new_v or '(empty)'}")

    # Package version diffs
    b_pkgs = base.get("key_packages") or {}
    c_pkgs = curr.get("key_packages") or {}
    for pk in sorted(set(b_pkgs) | set(c_pkgs)):
        if b_pkgs.get(pk) != c_pkgs.get(pk):
            changes.append(f"[PACKAGE] {pk}: {b_pkgs.get(pk, '(not installed)')}  -->  {c_pkgs.get(pk, '(removed)')}")

    # Newly failed systemd units
    b_fail = set(base.get("failed_units") or [])
    c_fail = set(curr.get("failed_units") or [])
    for u in sorted(c_fail - b_fail):
        changes.append(f"[NEWLY FAILED SERVICE] {u}")
    for u in sorted(b_fail - c_fail):
        changes.append(f"[RECOVERED SERVICE] {u}")

    # Disk space drop > 10 GB
    try:
        d_diff = float(curr.get("disk_free_gb", 0)) - float(base.get("disk_free_gb", 0))
        if d_diff <= -10.0:
            changes.append(f"[DISK DROP] Free space dropped by {abs(round(d_diff, 1))} GB (Baseline {base.get('disk_free_gb')} GB -> Now {curr.get('disk_free_gb')} GB)")
    except Exception:
        pass

    header = [
        "======================================================================",
        "  GEMMA BENCH — DIFF AGAINST KNOWN-GOOD BASELINE",
        "======================================================================",
        f"Baseline Label : {base.get('label', 'Known-Good Baseline')} ({base.get('captured_at', '')})",
        f"Compared At    : {curr.get('captured_at', time.strftime('%Y-%m-%dT%H:%M:%S%z'))}",
        f"Changes Found  : {len(changes)}",
        "",
    ]
    body = changes if changes else ["No system, driver, package, or service drift detected since your Known-Good Baseline."]
    diff_text = "\n".join(header + body) + "\n"
    return {"ok": True, "has_baseline": True, "change_count": len(changes), "changes": changes, "diff_text": diff_text}


# ---------------------------------------------------------------------------
# 4. Full Hardware Profile, Target Software Logs & Startup-to-Now Service Logs
# ---------------------------------------------------------------------------
def build_hardware_and_system_profile() -> str:
    lines = [
        "======================================================================",
        "  GEMMA CORE DEBUG KIT — FULL HARDWARE & SYSTEM DIAGNOSTIC PROFILE",
        "======================================================================",
        f"Generated At   : {time.strftime('%Y-%m-%dT%H:%M:%S%z')}",
        f"Hostname       : {socket.gethostname()}",
        f"OS / Kernel    : {platform.system()} {platform.release()} ({platform.machine()})",
        f"Python         : {sys.version.split()[0]} | Cores: {os.cpu_count()}",
        f"Session        : {os.environ.get('XDG_SESSION_TYPE', 'unknown')} / {os.environ.get('XDG_CURRENT_DESKTOP', 'unknown')}",
        "",
    ]
    if platform.system().lower() == "linux":
        for label, cmd in (
            ("OS Release", ["cat", "/etc/os-release"]),
            ("CPU (lscpu)", ["lscpu"]),
            ("Memory (free -h)", ["free", "-h"]),
            ("Storage (df -h)", ["df", "-h", "-x", "tmpfs", "-x", "devtmpfs"]),
            ("PCI / GPU (lspci -nnk)", ["lspci", "-nnk"]),
            ("Vulkan Summary", ["vulkaninfo", "--summary"]),
            ("Failed Systemd Units", ["systemctl", "--failed", "--no-pager"]),
            ("Failed User Units", ["systemctl", "--user", "--failed", "--no-pager"]),
        ):
            if shutil.which(cmd[0]):
                out = _run_cmd(cmd, timeout=4.0)
                if out:
                    lines.append(f"--- {label} ---\n{out[:5000]}\n")
    lines.append("--- Live Telemetry Snapshot ---\n" + json.dumps(collect_live_telemetry(), indent=2))
    return redact_secrets("\n".join(lines) + "\n")


def build_target_software_logs(target: dict[str, Any]) -> str:
    app_name = str(target.get("app_name") or "").strip()
    pid = int(target.get("pid") or 0)
    service = str(target.get("service") or "").strip()
    custom_log = str(target.get("custom_log_path") or "").strip()
    lines = [
        "======================================================================",
        "  GEMMA CORE DEBUG KIT — TARGET SOFTWARE & SYSTEM ERROR LOGS",
        "======================================================================",
        f"Target App/Name : {app_name or '(system-wide)'} | PID: {pid or '(auto)'} | Service: {service or '(none)'}",
        "",
    ]
    if app_name or pid:
        lines.append("--- Target Process Snapshot ---\n" + json.dumps(_sample_target_process(app_name, pid), indent=2) + "\n")
    if platform.system().lower() == "linux" and shutil.which("journalctl"):
        if service:
            for flag in ("--user", ""):
                cmd = ["journalctl"] + ([flag] if flag else []) + ["-u", service, "-b", "--no-pager", "-n", "1000"]
                out = _run_cmd(cmd, timeout=5.0)
                if out and "-- No entries --" not in out:
                    lines.append(f"--- Service Log ({service}) ---\n{out[-40000:]}\n")
        if app_name:
            kw = "".join(c for c in app_name if c.isalnum() or c in "._- ")[:48].strip()
            if kw:
                out = _run_cmd(["journalctl", "-b", "--no-pager", "-g", kw, "-n", "350"], timeout=5.0)
                if out and "-- No entries --" not in out:
                    lines.append(f"--- Journal Matches ({kw}) ---\n{out[-25000:]}\n")
        if target.get("include_dmesg", True):
            km = _run_cmd(["journalctl", "-k", "-b", "-p", "err..warning", "--no-pager", "-n", "300"], timeout=5.0)
            if km:
                lines.append(f"--- Kernel Warnings/Errors ---\n{km[-25000:]}\n")
    if target.get("include_coredumps", True) and shutil.which("coredumpctl"):
        cd = _run_cmd(["coredumpctl", "list", "--no-pager", "-n", "20"], timeout=4.0)
        if cd:
            lines.append(f"--- Recent Crashes (coredumpctl) ---\n{cd}\n")
    if custom_log:
        p = Path(custom_log).expanduser()
        if p.is_file():
            lines.append(f"--- Custom Log Tail ({p}) ---\n{_read_text(p, 65536)}\n")
    return redact_secrets("\n".join(lines) + "\n")


def collect_full_service_logs(max_chars_per_section: int = 250_000) -> str:
    parts = [
        "======================================================================",
        "  GEMMA SUITE — FULL STARTUP-TO-NOW SERVICE LOGS",
        "======================================================================",
        f"Collected At: {time.strftime('%Y-%m-%dT%H:%M:%S%z')} | Host: {socket.gethostname()}",
        "",
    ]
    if platform.system().lower() == "linux" and shutil.which("journalctl"):
        for scope, unit in (
            ("--user", "gemma-studio.service"),
            ("--user", "gemma-bench.service"),
            ("--user", "ollama.service"),
            ("", "ollama.service"),
            ("--user", "gemmaturbo-bottom-deck-gamemode.service"),
            ("--user", "gemmaturbo-user-sync.service"),
        ):
            cmd = ["journalctl"] + ([scope] if scope else []) + ["-u", unit, "-b", "--no-pager", "-n", "1200"]
            out = _run_cmd(cmd, timeout=4.0)
            if out and "-- No entries --" not in out:
                parts.append(f"=== {unit} ({scope or 'system'}, startup-to-now) ===\n{out[-max_chars_per_section:]}\n")
    for log_file in (
        Path.home() / ".local/share/gemma-studio/server.log",
        Path.home() / ".config/gemma-studio/server.log",
    ):
        if log_file.is_file():
            parts.append(f"=== {log_file} ===\n{_read_text(log_file, max_chars_per_section)}\n")
    return redact_secrets("\n".join(parts) + "\n")


# ---------------------------------------------------------------------------
# 5. Unified Master Diagnostic Bundle (.zip) Builder (Auto-Includes Baseline Diff!)
# ---------------------------------------------------------------------------
def _telemetry_to_csv(samples: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["ts", "cpu_pct", "load_1m", "ram_used_pct", "ram_avail_gb", "swap_used_gb", "max_temp_c", "gpu_busy_pct", "disk_free_gb", "anomalies"])
    for s in samples:
        w.writerow([s.get("ts", ""), s.get("cpu_pct", ""), s.get("load_1m", ""), s.get("ram_used_pct", ""), s.get("ram_avail_gb", ""), s.get("swap_used_gb", ""), s.get("max_temp_c", ""), s.get("gpu_busy_pct", ""), s.get("disk_free_gb", ""), "; ".join(s.get("anomalies") or [])])
    return buf.getvalue()


def build_master_bundle(
    *,
    prefix: str = "Gemma-Debug-Bundle",
    privacy_level: str = "logs_only",
    title: str = "",
    description: str = "",
    base_debug_text: str = "",
    target: dict[str, Any] | None = None,
    samples: list[dict[str, Any]] | None = None,
    anomalies: list[str] | None = None,
    media_path: str | Path | None = None,
    media_bytes: bytes | None = None,
    media_ext: str = ".webm",
) -> dict[str, Any]:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out_dir = get_output_dir()
    bundle_name = f"{prefix}-{stamp}.zip"
    bundle_path = out_dir / bundle_name
    t_cfg = dict(target or {})
    samp = list(samples or [collect_live_telemetry(t_cfg)])
    anom = list(anomalies or [])
    p_info = PRIVACY_LEVELS.get(privacy_level, PRIVACY_LEVELS["logs_only"])

    desc_txt = "\n".join([
        "======================================================================",
        "  GEMMA SUITE — PROBLEM DESCRIPTION & SESSION SUMMARY",
        "======================================================================",
        f"Timestamp         : {time.strftime('%Y-%m-%dT%H:%M:%S%z')}",
        f"Privacy Level     : {privacy_level} ({p_info['label']})",
        f"Target Software   : {t_cfg.get('app_name') or t_cfg.get('service') or 'Gemma Suite / System-Wide'}",
        f"Telemetry Samples : {len(samp)} | Anomalies: {len(anom)}",
        f"Title             : {title.strip() or '(no title)'}",
        "",
        "--- User Problem Description ---",
        description.strip() or "(no description provided)",
        "",
        "--- Anomalies Detected ---",
        ("\n".join(f"- {a}" for a in anom) if anom else "(none)"),
        "",
    ])

    full_logs = redact_secrets((base_debug_text + "\n\n" if base_debug_text else "") + collect_full_service_logs())
    hw_profile = build_hardware_and_system_profile()
    target_logs = build_target_software_logs(t_cfg)
    baseline_diff = diff_against_baseline()

    included: list[str] = []
    with zipfile.ZipFile(bundle_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        def _w(name: str, text: str) -> None:
            zf.writestr(name, text.encode("utf-8"))
            included.append(name)

        if baseline_diff.get("has_baseline"):
            _w("00_diff_from_baseline.txt", baseline_diff["diff_text"])
        _w("01_problem_description.txt", desc_txt)
        _w("02_full_service_logs.txt", full_logs)
        _w("03_hardware_and_system_profile.txt", hw_profile)
        _w("04_live_telemetry_timeline.json", json.dumps({"samples": samp, "anomalies": anom}, indent=2) + "\n")
        _w("04_live_telemetry_timeline.csv", _telemetry_to_csv(samp))
        _w("05_target_software_and_service_logs.txt", target_logs)

        if media_path and Path(media_path).is_file() and Path(media_path).stat().st_size > 0:
            mp = Path(media_path)
            arc = f"06_voice_note{mp.suffix}" if privacy_level == "audio_only" else f"06_debug_recording{mp.suffix}"
            zf.write(mp, arcname=arc)
            included.append(arc)
            try:
                mp.unlink()
            except Exception:
                pass
        elif media_bytes:
            ext = media_ext if media_ext.startswith(".") else f".{media_ext}"
            arc = f"06_voice_note{ext}" if privacy_level == "audio_only" else f"06_debug_recording{ext}"
            zf.writestr(arc, media_bytes)
            included.append(arc)

        manifest = {
            "schema": "gemma-core-debug-bundle/v12.12.0",
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "privacy_level": privacy_level,
            "has_baseline_diff": bool(baseline_diff.get("has_baseline")),
            "baseline_changes": baseline_diff.get("change_count", 0),
            "target": t_cfg,
            "telemetry_sample_count": len(samp),
            "anomaly_count": len(anom),
            "files": included,
        }
        _w("bundle_manifest.json", json.dumps(manifest, indent=2) + "\n")

    latest = samp[-1]
    ai_summary = (
        f"{bundle_name} — Target: {t_cfg.get('app_name') or t_cfg.get('service') or 'System'} | "
        f"CPU: {latest.get('cpu_pct')}% | RAM: {latest.get('ram_used_pct')}% | "
        f"Baseline Changes: {baseline_diff.get('change_count', 0) if baseline_diff.get('has_baseline') else 'N/A'} | "
        f"Anomalies: {len(anom)}"
        + (f"\nUser Notes: {description.strip()}" if description.strip() else "")
    )
    with _LOCK:
        _REC_STATE["last_bundle_path"] = str(bundle_path)
        _REC_STATE["last_bundle_name"] = bundle_name
        _REC_STATE["last_ai_summary"] = ai_summary

    return {
        "ok": True,
        "bundle_name": bundle_name,
        "bundle_path": str(bundle_path),
        "size_kb": round(bundle_path.stat().st_size / 1024.0, 1),
        "has_baseline_diff": bool(baseline_diff.get("has_baseline")),
        "baseline_changes": baseline_diff.get("change_count", 0),
        "anomaly_count": len(anom),
        "files": included,
        "ai_summary": ai_summary,
    }


# ---------------------------------------------------------------------------
# 6. Standard Recording Session Control
# ---------------------------------------------------------------------------
def _rec_monitor_loop(stop_ev: threading.Event, target: dict[str, Any]) -> None:
    while not stop_ev.is_set():
        frame = collect_live_telemetry(target)
        with _LOCK:
            _REC_STATE["telemetry_samples"].append(frame)
            if len(_REC_STATE["telemetry_samples"]) > 600:
                _REC_STATE["telemetry_samples"] = _REC_STATE["telemetry_samples"][-600:]
            for a in frame["anomalies"]:
                entry = f"{frame['ts']} — {a}"
                if entry not in _REC_STATE["anomalies"]:
                    _REC_STATE["anomalies"].append(entry)
        stop_ev.wait(1.5)


def _launch_native_recorder(privacy_level: str, out_file: Path) -> tuple[subprocess.Popen | None, str]:
    b = detect_capture_backends()
    want_screen = PRIVACY_LEVELS[privacy_level]["screen"]
    want_mic = PRIVACY_LEVELS[privacy_level]["mic"]
    cmd: list[str] | None = None
    backend_name = "browser"
    if not want_screen and want_mic and b["has_ffmpeg"] and b["os"] == "linux":
        cmd = ["ffmpeg", "-y", "-f", "pulse", "-i", "default", "-c:a", "libopus", str(out_file)]
        backend_name = "ffmpeg-audio"
    elif want_screen:
        sb = b["screen_backend"]
        if sb == "wf-recorder":
            cmd = ["wf-recorder", "-f", str(out_file)] + (["--audio"] if want_mic else [])
            backend_name = "wf-recorder"
        elif sb == "ffmpeg-x11":
            cmd = ["ffmpeg", "-y", "-f", "x11grab", "-framerate", "24", "-i", os.environ.get("DISPLAY", ":0.0")]
            if want_mic:
                cmd += ["-f", "pulse", "-i", "default", "-c:a", "aac"]
            cmd += ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(out_file)]
            backend_name = "ffmpeg-x11"
    if not cmd:
        return None, "browser"
    try:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.35)
        return (proc, backend_name) if proc.poll() is None else (None, "browser")
    except Exception:
        return None, "browser"


def get_status() -> dict[str, Any]:
    with _LOCK:
        rec = bool(_REC_STATE["recording"])
        elapsed = round(time.time() - _REC_STATE["started_at"], 1) if rec and _REC_STATE["started_at"] else 0.0
        return {
            "ok": True,
            "recording": rec,
            "elapsed_sec": elapsed,
            "privacy_level": _REC_STATE["privacy_level"],
            "privacy_levels": list(PRIVACY_LEVELS.values()),
            "backend": _REC_STATE["backend"],
            "backends": detect_capture_backends(),
            "available_backends": detect_available_backends(),
            "baseline": get_baseline_status(),
            "last_bundle_name": _REC_STATE["last_bundle_name"],
            "last_bundle_path": _REC_STATE["last_bundle_path"],
            "last_ai_summary": _REC_STATE["last_ai_summary"],
            "downloads_dir": str(get_output_dir()),
        }


def start_recording(
    level: str | None = None,
    mic: bool = True,
    title: str = "",
    description: str = "",
    base_debug_text: str = "",
    target: dict[str, Any] | None = None,
    prefix: str = "Gemma-Debug-Bundle",
) -> dict[str, Any]:
    lvl = _normalize_level(level, mic)
    t_cfg = dict(target or {})
    if lvl == "logs_only":
        s1 = collect_live_telemetry(t_cfg)
        time.sleep(0.4)
        s2 = collect_live_telemetry(t_cfg)
        anoms = list(dict.fromkeys(f"{s['ts']} — {a}" for s in (s1, s2) for a in s.get("anomalies", [])))
        res = build_master_bundle(prefix=prefix, privacy_level="logs_only", title=title, description=description, base_debug_text=base_debug_text, target=t_cfg, samples=[s1, s2], anomalies=anoms)
        res["mode"] = "instant_logs_only"
        return res

    with _LOCK:
        if _REC_STATE["recording"]:
            return {"ok": False, "error": "Recording already active."}

    stamp = time.strftime("%Y%m%d-%H%M%S")
    tmp_media = Path(tempfile.gettempdir()) / f"gemma-rec-{stamp}{'.ogg' if lvl == 'audio_only' else '.mp4'}"
    proc, backend_name = _launch_native_recorder(lvl, tmp_media)
    stop_ev = threading.Event()
    mon = threading.Thread(target=_rec_monitor_loop, args=(stop_ev, t_cfg), daemon=True)
    with _LOCK:
        _REC_STATE.update({
            "recording": True, "session_id": stamp, "started_at": time.time(), "privacy_level": lvl,
            "backend": backend_name, "media_path": str(tmp_media) if proc else "", "proc": proc,
            "target": t_cfg, "title": title, "description": description, "telemetry_samples": [],
            "anomalies": [], "monitor_stop": stop_ev, "monitor_thread": mon,
        })
    mon.start()
    return {"ok": True, "recording": True, "mode": "native" if proc else "browser", "backend": backend_name, "privacy_level": lvl}


def stop_recording(base_debug_text: str = "", title: str = "", description: str = "", prefix: str = "Gemma-Debug-Bundle") -> dict[str, Any]:
    with _LOCK:
        proc, stop_ev, mon = _REC_STATE.get("proc"), _REC_STATE.get("monitor_stop"), _REC_STATE.get("monitor_thread")
        lvl, media_path, t_cfg = _REC_STATE["privacy_level"], _REC_STATE["media_path"], dict(_REC_STATE["target"])
        t_val = title or _REC_STATE["title"]
        d_val = description or _REC_STATE["description"]
        _REC_STATE.update({"recording": False, "proc": None, "monitor_stop": None, "monitor_thread": None})
    if stop_ev:
        stop_ev.set()
    if mon and mon.is_alive():
        mon.join(timeout=2.0)
    if proc is not None:
        try:
            proc.send_signal(signal.SIGINT)
            proc.wait(timeout=4.0)
        except Exception:
            try:
                proc.terminate()
                proc.wait(timeout=2.0)
            except Exception:
                proc.kill()
    with _LOCK:
        samples, anoms = list(_REC_STATE["telemetry_samples"]), list(_REC_STATE["anomalies"])
    return build_master_bundle(prefix=prefix, privacy_level=lvl, title=t_val, description=d_val, base_debug_text=base_debug_text, target=t_cfg, samples=samples, anomalies=anoms, media_path=media_path or None)


def save_uploaded_recording(blob: bytes, level: str = "screen_and_mic", ext: str = "webm", base_debug_text: str = "", title: str = "", description: str = "", prefix: str = "Gemma-Debug-Bundle") -> dict[str, Any]:
    with _LOCK:
        stop_ev, mon = _REC_STATE.get("monitor_stop"), _REC_STATE.get("monitor_thread")
        t_cfg = dict(_REC_STATE["target"])
        _REC_STATE.update({"recording": False, "monitor_stop": None, "monitor_thread": None})
    if stop_ev:
        stop_ev.set()
    if mon and mon.is_alive():
        mon.join(timeout=2.0)
    with _LOCK:
        samples, anoms = list(_REC_STATE["telemetry_samples"]), list(_REC_STATE["anomalies"])
    return build_master_bundle(prefix=prefix, privacy_level=_normalize_level(level), title=title, description=description, base_debug_text=base_debug_text, target=t_cfg, samples=samples, anomalies=anoms, media_bytes=blob, media_ext=ext)


def open_recordings_folder() -> dict[str, Any]:
    d = get_output_dir()
    sys_name = platform.system().lower()
    try:
        if sys_name == "linux" and shutil.which("xdg-open"):
            subprocess.Popen(["xdg-open", str(d)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif sys_name == "darwin":
            subprocess.Popen(["open", str(d)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif sys_name == "windows":
            os.startfile(str(d))  # type: ignore[attr-defined]
        return {"ok": True, "path": str(d)}
    except Exception as exc:
        return {"ok": False, "path": str(d), "error": str(exc)}


# ---------------------------------------------------------------------------
# 7. Opt-In 60-Second Rolling Replay Buffer (Zero RAM/CPU When OFF)
# ---------------------------------------------------------------------------
def _replay_loop(stop_ev: threading.Event, target: dict[str, Any]) -> None:
    while not stop_ev.is_set():
        frame = collect_live_telemetry(target)
        with _REPLAY_LOCK:
            _REPLAY_STATE["telemetry_ring"].append(frame)
            for a in frame["anomalies"]:
                entry = f"{frame['ts']} — {a}"
                if entry not in _REPLAY_STATE["anomalies"]:
                    _REPLAY_STATE["anomalies"].append(entry)
        stop_ev.wait(1.5)


def get_replay_status() -> dict[str, Any]:
    with _REPLAY_LOCK:
        active = bool(_REPLAY_STATE["active"])
        elapsed = round(time.time() - _REPLAY_STATE["started_at"], 1) if active and _REPLAY_STATE["started_at"] else 0.0
        return {
            "ok": True, "active": active, "opt_in_default": False, "level": _REPLAY_STATE["level"],
            "backend": _REPLAY_STATE["backend"], "elapsed_sec": elapsed, "buffer_window_sec": 60,
            "sample_count": len(_REPLAY_STATE["telemetry_ring"]), "anomaly_count": len(_REPLAY_STATE["anomalies"]),
            "last_bundle_name": _REPLAY_STATE["last_bundle_name"], "last_bundle_path": _REPLAY_STATE["last_bundle_path"],
        }


def enable_replay_mode(level: str = "logs_only", target: dict[str, Any] | None = None) -> dict[str, Any]:
    lvl = _normalize_level(level)
    with _REPLAY_LOCK:
        if _REPLAY_STATE["active"]:
            return {**get_replay_status(), "already_active": True}
    seg_dir = Path(tempfile.mkdtemp(prefix="gemma_replay60_"))
    stop_ev = threading.Event()
    t_cfg = dict(target or {})
    mon = threading.Thread(target=_replay_loop, args=(stop_ev, t_cfg), daemon=True)
    with _REPLAY_LOCK:
        _REPLAY_STATE.update({
            "active": True, "started_at": time.time(), "level": lvl, "backend": "telemetry_ring",
            "seg_dir": str(seg_dir), "proc": None, "stop_ev": stop_ev, "thread": mon,
            "telemetry_ring": collections.deque(maxlen=40), "anomalies": collections.deque(maxlen=60), "target": t_cfg,
        })
    mon.start()
    return {"ok": True, "active": True, "level": lvl, "buffer_window_sec": 60}


def disable_replay_mode() -> dict[str, Any]:
    with _REPLAY_LOCK:
        proc, stop_ev, mon, seg_dir = _REPLAY_STATE.get("proc"), _REPLAY_STATE.get("stop_ev"), _REPLAY_STATE.get("thread"), _REPLAY_STATE.get("seg_dir") or ""
        _REPLAY_STATE.update({"active": False, "proc": None, "stop_ev": None, "thread": None, "seg_dir": ""})
        _REPLAY_STATE["telemetry_ring"].clear()
        _REPLAY_STATE["anomalies"].clear()
    if stop_ev:
        stop_ev.set()
    if mon and mon.is_alive():
        mon.join(timeout=2.0)
    if proc is not None:
        try:
            proc.terminate()
            proc.wait(timeout=2.0)
        except Exception:
            proc.kill()
    if seg_dir and Path(seg_dir).is_dir():
        shutil.rmtree(seg_dir, ignore_errors=True)
    return {"ok": True, "active": False, "freed": True}


def save_replay_bundle(title: str = "", description: str = "", base_debug_text: str = "") -> dict[str, Any]:
    with _REPLAY_LOCK:
        lvl = _REPLAY_STATE["level"]
        samples = list(_REPLAY_STATE["telemetry_ring"])
        anoms = list(_REPLAY_STATE["anomalies"])
        target = dict(_REPLAY_STATE["target"])
    res = build_master_bundle(prefix="Gemma-Replay-60s-Bundle", privacy_level=lvl, title=title or "Last 60s Replay", description=description, base_debug_text=base_debug_text, target=target, samples=samples, anomalies=anoms)
    with _REPLAY_LOCK:
        _REPLAY_STATE["last_bundle_name"] = res["bundle_name"]
        _REPLAY_STATE["last_bundle_path"] = res["bundle_path"]
    return res


# ---------------------------------------------------------------------------
# 8. 1-Click Mesh-Wide Debug Bundle Collector
# ---------------------------------------------------------------------------
def discover_mesh_peers(extra_peers: list[str] | None = None) -> list[dict[str, Any]]:
    peers: dict[str, dict[str, Any]] = {}
    if shutil.which("tailscale"):
        out = _run_cmd(["tailscale", "status", "--json"], timeout=3.0)
        if out:
            try:
                ts = json.loads(out)
                self_ips = set((ts.get("Self") or {}).get("TailscaleIPs") or [])
                for _k, p in (ts.get("Peer") or {}).items():
                    ips = p.get("TailscaleIPs") or []
                    ipv4 = next((ip for ip in ips if "." in ip), ips[0] if ips else "")
                    if ipv4 and ipv4 not in self_ips:
                        host = str(p.get("HostName") or ipv4).split(".")[0]
                        peers[ipv4] = {"name": host, "url": f"http://{ipv4}:8787", "source": "tailscale"}
            except Exception:
                pass
    for raw in (extra_peers or []):
        item = str(raw or "").strip()
        if not item:
            continue
        url = item.rstrip("/") if item.startswith(("http://", "https://")) else (f"http://{item}" if ":" in item else f"http://{item}:8787")
        key = url.replace("http://", "").replace("https://", "").split("/")[0]
        if key not in peers:
            peers[key] = {"name": key.replace(":", "_"), "url": url, "source": "manual"}
    return list(peers.values())


def _http_fetch(url: str, timeout: float = 5.0) -> tuple[bool, str]:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "GemmaCoreDebugKit/12.12.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return True, resp.read(2_500_000).decode("utf-8", errors="replace")
    except Exception as exc:
        return False, str(exc)


def _pull_peer(peer: dict[str, Any]) -> dict[str, Any]:
    base = peer["url"].rstrip("/")
    name = "".join(c if (c.isalnum() or c in "-_.") else "_" for c in str(peer.get("name") or "peer"))[:48] or "peer"
    candidates = [base]
    if base.endswith(":8787"):
        candidates.append(base[:-5] + ":8420")
    elif base.endswith(":8420"):
        candidates.append(base[:-5] + ":8787")
    ok_h, health = False, ""
    for cand in candidates:
        ok_h, health = _http_fetch(f"{cand}/api/health", timeout=4.0)
        if not ok_h:
            ok_h, health = _http_fetch(f"{cand}/api/node/health", timeout=3.5)
        if ok_h:
            base = cand
            break
    if not ok_h:
        return {"name": name, "url": base, "reachable": False, "error": health, "health": "", "logs": "", "telemetry": ""}
    ok_l, logs = _http_fetch(f"{base}/api/debug/export?format=txt", timeout=6.0)
    ok_t, telem = _http_fetch(f"{base}/api/debug/live-telemetry", timeout=4.0)
    return {"name": name, "url": base, "reachable": True, "error": "", "health": redact_secrets(health), "logs": redact_secrets(logs) if ok_l else f"(unavailable: {logs})", "telemetry": redact_secrets(telem) if ok_t else ""}


def collect_mesh_debug_bundle(title: str = "", description: str = "", extra_peers: list[str] | None = None, base_debug_text: str = "") -> dict[str, Any]:
    peers = discover_mesh_peers(extra_peers)
    remote: list[dict[str, Any]] = []
    if peers:
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, len(peers))) as pool:
            for fut in concurrent.futures.as_completed([pool.submit(_pull_peer, p) for p in peers]):
                try:
                    remote.append(fut.result())
                except Exception as exc:
                    remote.append({"name": "unknown", "url": "", "reachable": False, "error": str(exc), "health": "", "logs": "", "telemetry": ""})
    remote.sort(key=lambda r: (0 if r["reachable"] else 1, r["name"]))
    reachable_cnt = sum(1 for r in remote if r["reachable"])

    stamp = time.strftime("%Y%m%d-%H%M%S")
    bundle_name = f"Gemma-Mesh-Debug-Bundle-{stamp}.zip"
    bundle_path = get_output_dir() / bundle_name
    local_host = socket.gethostname()
    baseline_diff = diff_against_baseline()
    included: list[str] = []

    with zipfile.ZipFile(bundle_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        def _w(arc: str, text: str) -> None:
            zf.writestr(arc, text.encode("utf-8"))
            included.append(arc)

        overview = [
            f"Gemma Mesh-Wide Debug Bundle ({time.strftime('%Y-%m-%dT%H:%M:%S%z')})",
            f"Coordinator: {local_host} | Remote Peers: {reachable_cnt}/{len(remote)} reachable",
            "",
        ] + [f"  - {r['name']} ({r['url']}): {'ONLINE' if r['reachable'] else 'OFFLINE (' + r['error'][:70] + ')'}" for r in remote]
        _w("00_mesh_overview.txt", "\n".join(overview) + "\n")
        if baseline_diff.get("has_baseline"):
            _w("00_diff_from_baseline.txt", baseline_diff["diff_text"])
        _w("01_problem_description.txt", f"Title: {title or 'Mesh-Wide Debug'}\n\n{description or '(none)'}\n")
        _w(f"02_local_node/{local_host}_full_service_logs.txt", redact_secrets((base_debug_text + "\n\n" if base_debug_text else "") + collect_full_service_logs()))
        _w(f"02_local_node/{local_host}_hardware_profile.txt", build_hardware_and_system_profile())
        _w(f"02_local_node/{local_host}_live_telemetry.json", json.dumps(collect_live_telemetry(), indent=2) + "\n")
        for r in remote:
            folder = f"03_remote_nodes/{r['name']}"
            if r["reachable"]:
                _w(f"{folder}/health.json", r["health"])
                _w(f"{folder}/full_service_logs.txt", r["logs"])
                if r["telemetry"]:
                    _w(f"{folder}/live_telemetry.json", r["telemetry"])
            else:
                _w(f"{folder}/status.txt", f"Peer unreachable: {r['url']}\nError: {r['error']}\n")
        _w("bundle_manifest.json", json.dumps({"schema": "gemma-mesh-debug-bundle/v12.12.0", "local_node": local_host, "peers_discovered": len(remote), "peers_reachable": reachable_cnt, "files": included}, indent=2) + "\n")

    return {"ok": True, "bundle_name": bundle_name, "bundle_path": str(bundle_path), "size_kb": round(bundle_path.stat().st_size / 1024.0, 1), "local_node": local_host, "peers_discovered": len(remote), "peers_reachable": reachable_cnt, "files": included}


if os.environ.get("GEMMA_DEBUG_REPLAY", "").strip().lower() in ("1", "true", "yes"):
    try:
        enable_replay_mode(level=os.environ.get("GEMMA_DEBUG_REPLAY_LEVEL", "logs_only"))
    except Exception:
        pass
