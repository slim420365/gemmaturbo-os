#!/usr/bin/env python3
"""Gemma Node Agent v10.5.2 — Pure Python Stdlib Compute Node for Gemma Studio v10.5.2.

Runs with zero pip dependencies on:
  - ARM64 Linux (postmarketOS / ROCKNIX / Alpine)
  - Any secondary Linux or Windows PC / handheld
  - Android phones & handhelds (Termux)

Exposes:
  - GET  /                   Dual-screen / single-screen Appliance Kiosk UI
  - GET  /api/node/status    Live RAM, temp, battery, GPU, models, ready flags
  - POST /api/node/mode      Switch: offload | pool | swarm | standalone | idle
  - POST /api/node/thermal   Switch: cool | balanced | docked
  - POST /api/node/oled-dim  Toggle OLED screen dimming (Linux sysfs backlight)
  - POST /api/node/poweroff  Clean shutdown of AI processes (and optional OS poweroff)
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import pathlib
import platform
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
KIOSK_HTML = HERE / "node_kiosk.html"
PAIR_CFG_PATH = HERE / "pair_config.json"

STATE: dict[str, Any] = {
    "name": socket.gethostname() or "Gemma-Node",
    "mode": "offload",  # offload | pool | standalone | idle
    "thermal_profile": "balanced",  # cool | balanced | docked
    "connection": "usb",  # usb | lan
    "oled_dimmed": False,
    "saved_brightness": None,
    "pairing_token": "",
    "agent_port": 8790,
    "llama_port": 8791,
    "rpc_port": 50052,
    "models_dir": str(HERE / "models"),
    "active_model": "",
    "last_tok_s": 0.0,
}

PROCS: dict[str, subprocess.Popen[Any] | None] = {
    "llama": None,
    "rpc": None,
}
STATE.setdefault("swarm_compatible", True)
STATE.setdefault("battery_safe_default", True)
STATE.setdefault("require_charging_for_worker", True)
LOCK = threading.Lock()


def _load_pair_config() -> None:
    if PAIR_CFG_PATH.exists():
        try:
            cfg = json.loads(PAIR_CFG_PATH.read_text(encoding="utf-8"))
            for k in ("pairing_token", "agent_port", "llama_port", "rpc_port"):
                if cfg.get(k):
                    STATE[k] = cfg[k]
        except Exception:
            pass


def _read_ram_gb() -> tuple[float | None, float | None]:
    sys_name = platform.system().lower()
    if sys_name == "linux" and Path("/proc/meminfo").exists():
        info: dict[str, int] = {}
        try:
            for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
                parts = line.split()
                if len(parts) >= 2 and parts[1].isdigit():
                    info[parts[0].rstrip(":")] = int(parts[1])
            tot = info.get("MemTotal", 0)
            avail = info.get("MemAvailable", info.get("MemFree", 0))
            if tot > 0:
                return round(tot / (1024 * 1024), 1), round(avail / (1024 * 1024), 1)
        except Exception:
            pass
    elif sys_name == "windows":
        try:
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
            return (
                round(stat.ullTotalPhys / (1024 ** 3), 1),
                round(stat.ullAvailPhys / (1024 ** 3), 1),
            )
        except Exception:
            pass
    return None, None


def _read_temp_c() -> float | None:
    if platform.system().lower() != "linux":
        return None
    temps: list[float] = []
    for p in glob.glob("/sys/class/thermal/thermal_zone*/temp"):
        try:
            val = int(Path(p).read_text(encoding="utf-8").strip())
            c = val / 1000.0 if val > 200 else float(val)
            if 15.0 <= c <= 115.0:
                temps.append(c)
        except Exception:
            continue
    return round(max(temps), 1) if temps else None

def _read_fan_rpms() -> list[dict[str, Any]]:
    """Read Linux hwmon fan RPM and PWM values when exposed by kernel drivers."""
    fans: list[dict[str, Any]] = []
    for p in sorted(glob.glob("/sys/class/hwmon/hwmon*/fan*_input")):
        try:
            rpm = int(pathlib.Path(p).read_text(encoding="utf-8").strip())
            pwm_p = p.replace("fan", "pwm").replace("_input", "")
            pwm_val = None
            if pathlib.Path(pwm_p).is_file():
                try:
                    pwm_val = int(pathlib.Path(pwm_p).read_text(encoding="utf-8").strip())
                except Exception:
                    pass
            fans.append({"sensor": pathlib.Path(p).parent.name + "/" + pathlib.Path(p).name, "rpm": rpm, "pwm": pwm_val})
        except Exception:
            pass
    return fans


def _read_cpu_load_and_freq() -> dict[str, Any]:
    """Read OS load average and approximate CPU frequency (MHz) — Linux primary, macOS/Windows fallbacks."""
    sys_name = platform.system().lower()
    load_1m = None
    freq_mhz = None
    try:
        load_1m = round(os.getloadavg()[0], 2)
    except Exception:
        pass
    if sys_name == "linux":
        freqs: list[float] = []
        for p in glob.glob("/sys/devices/system/cpu/cpu*/cpufreq/scaling_cur_freq"):
            try:
                freqs.append(int(pathlib.Path(p).read_text(encoding="utf-8").strip()) / 1000.0)
            except Exception:
                pass
        if freqs:
            freq_mhz = round(sum(freqs) / len(freqs), 0)
    elif sys_name == "darwin":
        try:
            hz_txt = subprocess.check_output(
                ["sysctl", "-n", "hw.cpufrequency"], text=True, stderr=subprocess.DEVNULL, timeout=2
            ).strip()
            if hz_txt.isdigit() and int(hz_txt) > 0:
                freq_mhz = round(int(hz_txt) / 1_000_000.0, 0)
        except Exception:
            pass
    elif sys_name == "windows":
        try:
            ps = "pwsh" if subprocess.call(["where", "pwsh"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0 else "powershell"
            out = subprocess.check_output(
                [ps, "-NoProfile", "-Command",
                 "$p = Get-CimInstance Win32_Processor | Select-Object -First 1 LoadPercentage,CurrentClockSpeed; Write-Output ($p.LoadPercentage.ToString() + ',' + $p.CurrentClockSpeed.ToString())"],
                text=True, stderr=subprocess.DEVNULL, timeout=4,
            ).strip()
            if "," in out:
                lp, cs = out.split(",", 1)
                if lp.strip().isdigit():
                    load_1m = round(float(lp.strip()) / 100.0 * max(1, os.cpu_count() or 1), 2)
                if cs.strip().isdigit():
                    freq_mhz = float(cs.strip())
        except Exception:
            pass
    return {"load_1m": load_1m, "avg_cpu_mhz": freq_mhz}


def _compute_thermal_policy(temp_c: float | None, profile: str = "balanced") -> dict[str, Any]:
    """Compute recommended fan speed % and throttle advisory from temperature & profile."""
    if temp_c is None:
        return {
            "temp_c": None,
            "profile": profile,
            "recommended_fan_pct": 55 if profile == "cool" else (45 if profile == "balanced" else 65),
            "status": "unknown",
            "warn": False,
            "throttle_recommended": False,
        }
    warn = temp_c >= 82.0
    throttle = temp_c >= 90.0
    if temp_c >= 88.0:
        fan_pct = 100
    elif temp_c >= 78.0:
        fan_pct = 85 if profile == "cool" else 75
    elif temp_c >= 65.0:
        fan_pct = 65 if profile == "cool" else 55
    else:
        fan_pct = 45 if profile == "cool" else 35
    if profile == "docked" and fan_pct < 60:
        fan_pct = 60
    return {
        "temp_c": temp_c,
        "profile": profile,
        "recommended_fan_pct": fan_pct,
        "status": "throttle" if throttle else ("warm" if warn else "ok"),
        "warn": warn,
        "throttle_recommended": throttle,
    }


def _apply_fan_pwm_safe(fan_pct: int, auto_mode: bool = False) -> dict[str, Any]:
    """Safely apply Linux hwmon PWM control (sets pwm*_enable=1 manual or 2 auto first)."""
    pct = max(25, min(100, int(fan_pct)))
    pwm_target = int(round(pct * 2.55))
    written: list[str] = []
    for p in sorted(glob.glob("/sys/class/hwmon/hwmon*/pwm[0-9]")):
        en_p = p + "_enable"
        try:
            if auto_mode and pathlib.Path(en_p).is_file() and os.access(en_p, os.W_OK):
                pathlib.Path(en_p).write_text("2", encoding="utf-8")
                written.append(en_p)
                continue
            if pathlib.Path(en_p).is_file() and os.access(en_p, os.W_OK):
                pathlib.Path(en_p).write_text("1", encoding="utf-8")
            if os.access(p, os.W_OK):
                pathlib.Path(p).write_text(str(pwm_target), encoding="utf-8")
                written.append(p)
        except Exception:
            pass
    return {
        "attempted": True,
        "auto_mode": auto_mode,
        "pwm_target": None if auto_mode else pwm_target,
        "written_count": len(written),
        "written": written,
    }


def _read_thermals_payload() -> dict[str, Any]:
    temp_c = _read_temp_c()
    prof = str(STATE.get("thermal_profile") or "balanced")
    policy = _compute_thermal_policy(temp_c, prof)
    fans = _read_fan_rpms()
    cpu_info = _read_cpu_load_and_freq()
    return {
        "ok": True,
        "thermal_profile": prof,
        "temp_c": temp_c,
        "fans": fans,
        "fan_count": len(fans),
        "cpu": cpu_info,
        "policy": policy,
    }


def _read_battery() -> tuple[int | None, bool | None]:
    sys_name = platform.system().lower()
    if sys_name == "linux":
        for base in glob.glob("/sys/class/power_supply/BAT*") + glob.glob("/sys/class/power_supply/battery"):
            cap_p = Path(base) / "capacity"
            st_p = Path(base) / "status"
            if cap_p.exists():
                try:
                    pct = int(cap_p.read_text(encoding="utf-8").strip())
                    st = st_p.read_text(encoding="utf-8").strip().lower() if st_p.exists() else ""
                    charging = st in ("charging", "full", "not charging")
                    return pct, charging
                except Exception:
                    pass
        return None, None
    if sys_name == "darwin":
        try:
            raw = subprocess.check_output(["pmset", "-g", "batt"], text=True, stderr=subprocess.DEVNULL, timeout=2)
            m = re.search(r"(\d{1,3})%", raw)
            if m:
                pct = int(m.group(1))
                charging = ("ac power" in raw.lower()) or ("charging" in raw.lower() and "discharging" not in raw.lower())
                return pct, charging
        except Exception:
            pass
        return None, None
    if sys_name == "windows":
        try:
            ps = "pwsh" if subprocess.call(["where", "pwsh"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0 else "powershell"
            out = subprocess.check_output(
                [ps, "-NoProfile", "-Command",
                 "$b = Get-CimInstance Win32_Battery | Select-Object -First 1 EstimatedChargeRemaining,BatteryStatus; if ($b) { Write-Output ($b.EstimatedChargeRemaining.ToString() + ',' + $b.BatteryStatus.ToString()) }"],
                text=True, stderr=subprocess.DEVNULL, timeout=4,
            ).strip()
            if "," in out:
                pct_s, st_s = out.split(",", 1)
                if pct_s.strip().isdigit():
                    return int(pct_s.strip()), st_s.strip() in ("2", "6", "7", "8", "9")
        except Exception:
            pass
        return None, None
    return None, None


def _detect_gpu() -> str:
    arch = platform.machine().lower()
    if platform.system().lower() == "linux":
        for p in glob.glob("/sys/class/drm/card*/device/uevent"):
            try:
                txt = Path(p).read_text(encoding="utf-8")
                if "msm" in txt or "kgsl" in txt:
                    return "Adreno Vulkan (Turnip)"
                if "amdgpu" in txt:
                    return "AMD Radeon Vulkan"
            except Exception:
                pass
        if "aarch64" in arch or "arm64" in arch:
            return "ARM64 SoC (Vulkan/NEON)"
    return f"{platform.system()} ({arch})"


def _list_gguf_models() -> list[str]:
    mdir = Path(STATE["models_dir"])
    if not mdir.exists():
        return []
    return sorted(p.name for p in mdir.glob("*.gguf"))


def _stop_proc(key: str) -> None:
    proc = PROCS.get(key)
    if proc is not None:
        try:
            proc.terminate()
            proc.wait(timeout=3)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        PROCS[key] = None


def _stop_all_procs() -> None:
    _stop_proc("llama")
    _stop_proc("rpc")


def _apply_mode(mode: str, model_file: str = "") -> dict[str, Any]:
    with LOCK:
        if mode not in ("offload", "pool", "swarm", "standalone", "idle"):
            return {"ok": False, "error": "Invalid mode"}
        _stop_all_procs()
        STATE["mode"] = mode

        if mode == "idle":
            return {"ok": True, "mode": mode}

        if mode == "pool":
            rpc_bin = shutil.which("rpc-server")
            if not rpc_bin:
                return {"ok": False, "error": "rpc-server not found in PATH. Build llama.cpp with -DGGML_RPC=ON."}
            cmd = [rpc_bin, "-H", "0.0.0.0", "-p", str(STATE["rpc_port"])]
            PROCS["rpc"] = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return {"ok": True, "mode": mode, "rpc_port": STATE["rpc_port"]}

        # offload or standalone: launch llama-server if binary + GGUF exist (or rely on Ollama on 11434)
        llama_bin = shutil.which("llama-server")
        models = _list_gguf_models()
        chosen = model_file if (model_file and (Path(STATE["models_dir"]) / model_file).exists()) else (models[0] if models else "")
        if llama_bin and chosen:
            mpath = str(Path(STATE["models_dir"]) / chosen)
            threads = "4" if STATE["thermal_profile"] == "cool" else ("6" if STATE["thermal_profile"] == "balanced" else "8")
            cmd = [
                llama_bin,
                "-m", mpath,
                "--host", "0.0.0.0",
                "--port", str(STATE["llama_port"]),
                "-ngl", "99",
                "-t", threads,
            ]
            PROCS["llama"] = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            STATE["active_model"] = chosen
            return {"ok": True, "mode": mode, "model": chosen, "llama_port": STATE["llama_port"]}

        # If Ollama is running locally on this node, report it as ready on 11434
        if _port_open("127.0.0.1", 11434):
            STATE["llama_port"] = 11434
            return {"ok": True, "mode": mode, "backend": "ollama", "llama_port": 11434}

        return {
            "ok": True,
            "mode": mode,
            "note": "Waiting for a .gguf model in mesh-node/models/ or running Ollama instance.",
        }


def _port_open(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.4):
            return True
    except Exception:
        return False


def _toggle_oled_dim(dim: bool) -> dict[str, Any]:
    STATE["oled_dimmed"] = bool(dim)
    if platform.system().lower() == "linux":
        for bl in glob.glob("/sys/class/backlight/*/brightness"):
            bp = Path(bl)
            try:
                if dim:
                    if STATE["saved_brightness"] is None:
                        STATE["saved_brightness"] = bp.read_text(encoding="utf-8").strip()
                    bp.write_text("0", encoding="utf-8")
                elif STATE["saved_brightness"] is not None:
                    bp.write_text(str(STATE["saved_brightness"]), encoding="utf-8")
                    STATE["saved_brightness"] = None
            except Exception:
                pass
    return {"ok": True, "oled_dimmed": STATE["oled_dimmed"]}


def _get_status() -> dict[str, Any]:
    ram_tot, ram_free = _read_ram_gb()
    temp_c = _read_temp_c()
    batt_pct, charging = _read_battery()
    llama_running = (PROCS["llama"] is not None and PROCS["llama"].poll() is None) or _port_open("127.0.0.1", int(STATE["llama_port"]))
    rpc_running = (PROCS["rpc"] is not None and PROCS["rpc"].poll() is None) or _port_open("127.0.0.1", int(STATE["rpc_port"]))
    return {
        "ok": True,
        "name": STATE["name"],
        "mode": STATE["mode"],
        "thermal_profile": STATE["thermal_profile"],
        "connection": STATE["connection"],
        "oled_dimmed": STATE["oled_dimmed"],
        "arch": platform.machine(),
        "os": f"{platform.system()} {platform.release()}",
        "gpu": _detect_gpu(),
        "ram_total_gb": ram_tot,
        "ram_free_gb": ram_free,
        "temp_c": temp_c,
        "battery_pct": batt_pct,
        "charging": charging,
        "models": _list_gguf_models(),
        "active_model": STATE["active_model"],
        "llama_port": int(STATE["llama_port"]),
        "rpc_port": int(STATE["rpc_port"]),
        "llama_ready": llama_running,
        "rpc_ready": rpc_running,
    }



import ipaddress as _node_ipaddress
from urllib.parse import urlparse as _node_urlparse

_NODE_TS_NET = _node_ipaddress.ip_network("100.64.0.0/10")

def _node_is_private_ip(ip_str: str) -> bool:
    s = (ip_str or "").strip().strip("[]").split("%")[0]
    if s in ("127.0.0.1", "::1", "localhost"):
        return True
    try:
        addr = _node_ipaddress.ip_address(s)
        if isinstance(addr, _node_ipaddress.IPv6Address) and addr.ipv4_mapped:
            addr = addr.ipv4_mapped
        if addr.is_loopback or addr.is_private or addr.is_link_local:
            return True
        return isinstance(addr, _node_ipaddress.IPv4Address) and addr in _NODE_TS_NET
    except ValueError:
        return False

def _node_safe_origin(origin: str) -> str:
    if not origin:
        return ""
    try:
        p = _node_urlparse(origin)
        h = (p.hostname or "").lower()
        if p.scheme in ("http", "https") and (
            h in ("localhost", "127.0.0.1", "::1") or h.endswith(".local") or h.endswith(".ts.net") or _node_is_private_ip(h)
        ):
            return origin
    except Exception:
        pass
    return ""

class NodeHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args: Any) -> None:
        return

    def _send_json(self, code: int, data: dict[str, Any]) -> None:
        raw = json.dumps(data).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        _orig = _node_safe_origin(self.headers.get("Origin", ""))
        if _orig:
            self.send_header("Access-Control-Allow-Origin", _orig)
            self.send_header("Vary", "Origin")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(raw)

    def _check_auth(self) -> bool:
        tok = STATE.get("pairing_token", "")
        if not tok:
            return True
        if self.client_address[0] in ("127.0.0.1", "::1"):
            return True
        hdr = self.headers.get("X-Mesh-Token", "")
        return hdr == tok

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        _orig = _node_safe_origin(self.headers.get("Origin", ""))
        if _orig:
            self.send_header("Access-Control-Allow-Origin", _orig)
            self.send_header("Vary", "Origin")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Mesh-Token")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            if KIOSK_HTML.exists():
                raw = KIOSK_HTML.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            self._send_json(404, {"ok": False, "error": "node_kiosk.html missing"})
            return
        if path == "/api/node/thermals":
            self._send_json(200, _read_thermals_payload())
            return
        if path == "/api/node/status":
            if not self._check_auth():
                self._send_json(401, {"ok": False, "error": "Invalid X-Mesh-Token"})
                return
            self._send_json(200, _get_status())
            return
        if path == "/api/debug/status":
            self._send_json(200, _node_debug.get_debug_status())
            return
        if path == "/api/debug/export":
            raw = _node_debug.format_export_text(limit=150).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="gemmaturbo-node-debug.txt"')
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return
        self._send_json(404, {"ok": False, "error": "Not found"})

    def do_POST(self) -> None:
        if not self._check_auth():
            self._send_json(401, {"ok": False, "error": "Invalid X-Mesh-Token"})
            return
        path = self.path.split("?", 1)[0]
        if path == "/api/node/upload-model":
            raw_name = Path(self.headers.get("X-Model-Filename", "model.gguf")).name
            safe_name = "".join(c for c in raw_name if c.isalnum() or c in "._-").strip(".")
            if not safe_name.lower().endswith(".gguf"):
                self._send_json(400, {"ok": False, "error": "Filename must end with .gguf"})
                return
            length = int(self.headers.get("Content-Length", "0") or 0)
            mdir = Path(STATE["models_dir"])
            mdir.mkdir(parents=True, exist_ok=True)
            dest = mdir / safe_name
            tmp = dest.with_suffix(".gguf.part")
            remaining = length
            written = 0
            try:
                with tmp.open("wb") as fh:
                    while remaining > 0:
                        chunk = self.rfile.read(min(1024 * 1024, remaining))
                        if not chunk:
                            break
                        fh.write(chunk)
                        written += len(chunk)
                        remaining -= len(chunk)
                tmp.replace(dest)
                self._send_json(200, {"ok": True, "filename": safe_name, "bytes": written, "models": _list_gguf_models()})
            except Exception as exc:
                try:
                    tmp.unlink(missing_ok=True)
                except Exception:
                    pass
                self._send_json(500, {"ok": False, "error": str(exc)})
            return
        length = int(self.headers.get("Content-Length", "0") or 0)
        body = {}
        if length > 0:
            try:
                body = json.loads(self.rfile.read(length).decode("utf-8"))
            except Exception:
                body = {}
        if path == "/api/node/mode":
            res = _apply_mode(str(body.get("mode", "offload")), str(body.get("model", "")))
            self._send_json(200, res)
            return
        if path == "/api/node/thermal":
            prof = str(body.get("profile", "balanced"))
            if prof in ("cool", "balanced", "docked"):
                STATE["thermal_profile"] = prof
            _tp = _read_thermals_payload()
            _pwm = _apply_fan_pwm_safe(_tp["policy"]["recommended_fan_pct"]) if body.get("apply_fan_pwm") else {"attempted": False}
            self._send_json(200, {"ok": True, "thermal_profile": STATE["thermal_profile"], "policy": _tp["policy"], "fan_pwm": _pwm})
            return
        if path == "/api/node/connection":
            conn = str(body.get("connection", "usb"))
            if conn in ("usb", "lan"):
                STATE["connection"] = conn
            self._send_json(200, {"ok": True, "connection": STATE["connection"]})
            return
        if path == "/api/node/oled-dim":
            res = _toggle_oled_dim(bool(body.get("dim", not STATE["oled_dimmed"])))
            self._send_json(200, res)
            return
        if path == "/api/node/poweroff":
            _stop_all_procs()
            self._send_json(200, {"ok": True, "message": "Compute processes stopped cleanly."})
            if body.get("os_poweroff") and platform.system().lower() == "linux":
                subprocess.Popen(["poweroff"])
            return
        self._send_json(404, {"ok": False, "error": "Not found"})




def join_gemma_cluster(peer_url: str, code: str) -> int:
    """Join an existing Gemma Suite v10.5.2 cluster (A, B, C, D... N) using a 6-digit code."""
    import urllib.request
    base = peer_url.strip().rstrip("/")
    if not base.startswith("http"):
        base = f"http://{base}"
    clean_code = code.strip()
    print(f"[Gemma Node v12.3.4] Joining cluster peer {base} with 6-digit code…")
    req = urllib.request.Request(
        f"{base}/api/account/pair/fetch",
        data=json.dumps({"code": clean_code}).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "Gemma-Node-Agent/10.5.2"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10.0) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    if not res.get("ok") or not isinstance(res.get("envelope"), dict):
        print(f"[ERROR] {res.get('error') or 'Invalid pairing response'}")
        return 1
    out_dir = Path.home() / ".local" / "share" / "gemma-studio"
    out_dir.mkdir(parents=True, exist_ok=True)
    vault_path = out_dir / "pending_cluster_vault.json"
    vault_path.write_text(json.dumps({"peer_url": base, "code": clean_code, "envelope": res["envelope"]}, indent=2), encoding="utf-8")
    try:
        os.chmod(vault_path, 0o600)
    except Exception:
        pass
    # Register this ARM64/Termux node back onto the cluster peer
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(0.25)
            s.connect(("8.8.8.8", 80))
            my_ip = str(s.getsockname()[0])
    except Exception:
        my_ip = "127.0.0.1"
    confirm_req = urllib.request.Request(
        f"{base}/api/account/pair/confirm",
        data=json.dumps({
            "code": clean_code,
            "peer_info": {"name": socket.gethostname() or STATE["name"], "host": my_ip, "studio_port": 8420, "node_port": int(STATE["agent_port"])},
        }).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "Gemma-Node-Agent/10.5.2"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(confirm_req, timeout=5.0) as cresp:
            cres = json.loads(cresp.read().decode("utf-8"))
            print(f"[ok] Registered as cluster peer (total nodes: {cres.get('mesh_nodes_count', '?')})! Saved envelope to {vault_path}")
    except Exception as exc:
        print(f"[warn] Pulled vault envelope, but peer confirm returned: {exc}")
    return 0



def install_node_service(name: str = "gemma-node", mode: str = "offload", port: int = 8790) -> dict[str, Any]:
    """Install OS auto-start service for this node (Linux systemd --user, macOS launchd, Windows schtasks)."""
    sys_name = platform.system().lower()
    script_path = str(Path(__file__).resolve())
    py_exe = sys.executable
    if sys_name == "linux":
        unit_dir = Path.home() / ".config" / "systemd" / "user"
        unit_dir.mkdir(parents=True, exist_ok=True)
        unit_file = unit_dir / "gemma-node-agent.service"
        unit_file.write_text(
            f"[Unit]\nDescription=Gemma Suite Node Agent\nAfter=network-online.target\n\n"
            f"[Service]\nExecStart={py_exe} {script_path} --name {name} --mode {mode} --port {port}\n"
            f"Restart=always\nRestartSec=5\n\n[Install]\nWantedBy=default.target\n",
            encoding="utf-8",
        )
        try:
            subprocess.run(["systemctl", "--user", "daemon-reload"], check=False, timeout=5)
            subprocess.run(["systemctl", "--user", "enable", "--now", "gemma-node-agent.service"], check=False, timeout=5)
        except Exception:
            pass
        return {"ok": True, "os": "linux", "service_file": str(unit_file)}
    if sys_name == "darwin":
        plist = Path.home() / "Library" / "LaunchAgents" / "com.gemmasuite.node.plist"
        plist.parent.mkdir(parents=True, exist_ok=True)
        plist.write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
            f'<plist version="1.0"><dict><key>Label</key><string>com.gemmasuite.node</string>'
            f'<key>ProgramArguments</key><array><string>{py_exe}</string><string>{script_path}</string>'
            f'<string>--name</string><string>{name}</string><string>--mode</string><string>{mode}</string>'
            f'<string>--port</string><string>{port}</string></array><key>RunAtLoad</key><true/><key>KeepAlive</key><true/></dict></plist>\n',
            encoding="utf-8",
        )
        return {"ok": True, "os": "darwin", "service_file": str(plist)}
    if sys_name == "windows":
        cmd = f'schtasks /Create /F /SC ONLOGON /TN "GemmaNodeAgent" /TR "\"{py_exe}\" \"{script_path}\" --name {name} --mode {mode} --port {port}"'
        return {"ok": True, "os": "windows", "command": cmd}
    return {"ok": False, "error": f"Unsupported OS: {sys_name}"}


from gemma_core import debug_logger as _node_debug


def main() -> None:
    _load_pair_config()
    ap = argparse.ArgumentParser(description="Gemma Node Agent v10.5.2")
    ap.add_argument("--name", default=STATE["name"])
    ap.add_argument("--mode", default="offload", choices=["offload", "pool", "standalone", "idle"])
    ap.add_argument("--port", type=int, default=int(STATE["agent_port"]))
    ap.add_argument("--install-service", action="store_true", help="Install OS auto-start service (systemd/launchd/schtasks)")
    ap.add_argument("--token", default=STATE["pairing_token"])
    ap.add_argument("--models-dir", default=STATE["models_dir"])
    ap.add_argument("--join", nargs=2, metavar=("PEER_URL", "CODE"), help="Join a Gemma Studio cluster using a 6-digit pairing code")
    args = ap.parse_args()
    if getattr(args, "install_service", False):
        print(json.dumps(install_node_service(name=args.name, mode=args.mode, port=args.port), indent=2))
        return
    if args.join:
        raise SystemExit(join_gemma_cluster(args.join[0], args.join[1]))

    STATE["name"] = args.name
    STATE["agent_port"] = args.port
    STATE["pairing_token"] = args.token
    STATE["models_dir"] = args.models_dir

    def _cleanup(*_a: Any) -> None:
        _stop_all_procs()
        sys.exit(0)

    signal.signal(signal.SIGINT, _cleanup)
    signal.signal(signal.SIGTERM, _cleanup)

    _node_debug.install_global_hooks("gemmaturbo-node", "4.3.4")
    _apply_mode(args.mode)
    srv = ThreadingHTTPServer(("0.0.0.0", args.port), NodeHandler)
    print(f"[Gemma Node v12.3.4] {STATE['name']} listening on http://0.0.0.0:{args.port} (mode={STATE['mode']})")
    try:
        srv.serve_forever()
    finally:
        _stop_all_procs()


if __name__ == "__main__":
    main()
