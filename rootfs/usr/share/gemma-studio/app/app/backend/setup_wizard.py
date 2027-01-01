"""Gemma Studio v10.5.2 — Guided First-Run Setup Wizard Backend.

Provides hardware detection, Ollama binary/service checks, cross-OS Ollama install/start
helpers, remote Ollama endpoint configuration, RAM-matched starter Gemma model picks,
and wizard completion persistence (`~/.gemma-studio/initial_setup.json`).
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SETUP_STATE_PATH = Path.home() / ".gemma-studio" / "initial_setup.json"
DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"


def _read_total_ram_gb() -> float:
    try:
        meminfo = Path("/proc/meminfo")
        if meminfo.is_file():
            for line in meminfo.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("MemTotal:"):
                    kb = int(line.split()[1])
                    return round(kb / (1024 * 1024), 1)
    except Exception:
        pass
    try:
        pages = os.sysconf("SC_PHYS_PAGES")
        page_size = os.sysconf("SC_PAGE_SIZE")
        if pages > 0 and page_size > 0:
            return round((pages * page_size) / (1024 ** 3), 1)
    except Exception:
        pass
    return 0.0


def _read_free_disk_gb() -> float:
    try:
        usage = shutil.disk_usage(Path.home())
        return round(usage.free / (1024 ** 3), 1)
    except Exception:
        return 0.0


def _read_cpu_info() -> dict[str, Any]:
    return {
        "cores": os.cpu_count() or 1,
        "arch": platform.machine() or "unknown",
        "processor": platform.processor() or platform.machine() or "unknown",
    }


def _read_distro() -> str:
    os_release = Path("/etc/os-release")
    if os_release.is_file():
        try:
            for line in os_release.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("PRETTY_NAME="):
                    return line.split("=", 1)[1].strip().strip('"')
        except Exception:
            pass
    return f"{platform.system()} {platform.release()}".strip()


def _detect_battery() -> dict[str, Any]:
    ps_dir = Path("/sys/class/power_supply")
    if not ps_dir.is_dir():
        return {"has_battery": False, "on_ac": True, "percent": None}
    has_bat = False
    on_ac = True
    pct: int | None = None
    try:
        for item in ps_dir.iterdir():
            tfile = item / "type"
            if not tfile.is_file():
                continue
            ptype = tfile.read_text(encoding="utf-8", errors="ignore").strip().lower()
            if ptype == "battery":
                has_bat = True
                cfile = item / "capacity"
                if cfile.is_file():
                    pct = int(cfile.read_text(encoding="utf-8").strip())
                sfile = item / "status"
                if sfile.is_file():
                    st = sfile.read_text(encoding="utf-8").strip().lower()
                    if st == "discharging":
                        on_ac = False
            elif ptype == "mains":
                ofile = item / "online"
                if ofile.is_file() and ofile.read_text(encoding="utf-8").strip() == "1":
                    on_ac = True
    except Exception:
        pass
    return {"has_battery": has_bat, "on_ac": on_ac, "percent": pct}


def load_setup_state() -> dict[str, Any]:
    if SETUP_STATE_PATH.is_file():
        try:
            data = json.loads(SETUP_STATE_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {"wizard_completed": False, "skipped_steps": [], "ollama_url": DEFAULT_OLLAMA_URL}


def save_setup_state(updates: dict[str, Any]) -> dict[str, Any]:
    cur = load_setup_state()
    cur.update(updates)
    cur["updated_at"] = datetime.now(timezone.utc).isoformat()
    SETUP_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    SETUP_STATE_PATH.write_text(json.dumps(cur, indent=2) + "\n", encoding="utf-8")
    return cur


def get_ollama_install_command() -> str:
    sys_name = platform.system().lower()
    if sys_name.startswith("win"):
        return "winget install Ollama.Ollama"
    if sys_name == "darwin":
        return "brew install ollama || open https://ollama.com/download/mac"
    return "curl -fsSL https://ollama.com/install.sh | sh"


def recommend_models(ram_gb: float) -> list[dict[str, Any]]:
    recs = [
        {
            "name": "gemma3:1b",
            "label": "Gemma 3 1B (Ultra-Light)",
            "size_gb": 0.8,
            "tags": ["Fast", "Low RAM", "Chat"],
            "recommended": 0 < ram_gb < 10,
            "note": "Instant responses on low-memory devices and handhelds.",
        },
        {
            "name": "gemma3:4b",
            "label": "Gemma 3 4B (Balanced Default)",
            "size_gb": 3.3,
            "tags": ["Balanced", "Vision", "CAD", "Code"],
            "recommended": ram_gb == 0 or (10 <= ram_gb < 22),
            "note": "Sweet spot for 16 GB Linux, macOS, Windows, and handheld systems.",
        },
        {
            "name": "gemma3:12b",
            "label": "Gemma 3 12B (High Quality)",
            "size_gb": 8.1,
            "tags": ["Quality", "Vision", "CAD", "Code"],
            "recommended": ram_gb >= 22,
            "note": "Best local reasoning for 24–32 GB+ RAM systems.",
        },
    ]
    return recs


def check_ollama_binary_and_service(ollama_url: str = DEFAULT_OLLAMA_URL) -> dict[str, Any]:
    binary = shutil.which("ollama") or ""
    url = (ollama_url or DEFAULT_OLLAMA_URL).rstrip("/")
    running = False
    models: list[str] = []
    err = ""
    try:
        req = urllib.request.Request(f"{url}/api/tags", headers={"User-Agent": "Gemma-Studio-Setup/10.5.2"})
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            running = True
            models = [str(m.get("name") or "") for m in (data.get("models") or []) if m.get("name")]
    except Exception as exc:
        err = str(exc)
    return {
        "installed": bool(binary),
        "binary_path": binary,
        "url": url,
        "running": running,
        "models": models,
        "model_count": len(models),
        "error": "" if running else err,
        "install_command": get_ollama_install_command(),
    }


def start_ollama_service(timeout_s: float = 10.0) -> dict[str, Any]:
    state = load_setup_state()
    url = str(state.get("ollama_url") or DEFAULT_OLLAMA_URL)
    cur = check_ollama_binary_and_service(url)
    if cur["running"]:
        return {"ok": True, "already_running": True, "ollama": cur}
    if not cur["installed"]:
        return {
            "ok": False,
            "error": "Ollama is not installed yet.",
            "install_command": cur["install_command"],
            "ollama": cur,
        }

    # Try systemd user/system service first on Linux, then detached `ollama serve`
    started = False
    if platform.system().lower() == "linux" and shutil.which("systemctl"):
        for cmd in (["systemctl", "--user", "start", "ollama"], ["systemctl", "--no-ask-password", "start", "ollama"]):
            try:
                res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
                if res.returncode == 0:
                    started = True
                    break
            except Exception:
                pass

    if not started:
        try:
            subprocess.Popen(
                [cur["binary_path"], "serve"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
            )
            started = True
        except Exception as exc:
            return {"ok": False, "error": f"Failed to start Ollama: {exc}", "ollama": cur}

    deadline = time.time() + timeout_s
    while time.time() < deadline:
        check = check_ollama_binary_and_service(url)
        if check["running"]:
            return {"ok": True, "started": True, "ollama": check}
        time.sleep(0.5)

    return {
        "ok": False,
        "error": "Ollama was launched but did not respond on :11434 within 10 seconds.",
        "ollama": check_ollama_binary_and_service(url),
    }


def install_ollama() -> dict[str, Any]:
    cmd = get_ollama_install_command()
    sys_name = platform.system().lower()
    if shutil.which("ollama"):
        return start_ollama_service()
    if sys_name.startswith("win"):
        if shutil.which("winget"):
            try:
                res = subprocess.run(
                    ["winget", "install", "-e", "--id", "Ollama.Ollama", "--accept-source-agreements", "--accept-package-agreements"],
                    capture_output=True,
                    text=True,
                    timeout=300,
                )
                if res.returncode == 0:
                    return {"ok": True, "output": (res.stdout or "")[-800:], "ollama": check_ollama_binary_and_service()}
                return {"ok": False, "error": (res.stderr or res.stdout or "winget failed")[-500:], "install_command": cmd}
            except Exception as exc:
                return {"ok": False, "error": str(exc), "install_command": cmd}
        return {"ok": False, "error": "winget not found — run the command manually or download from ollama.com.", "install_command": cmd}

    if sys_name == "darwin":
        if shutil.which("brew"):
            try:
                res = subprocess.run(["brew", "install", "ollama"], capture_output=True, text=True, timeout=300)
                if res.returncode == 0:
                    return start_ollama_service()
                return {"ok": False, "error": (res.stderr or res.stdout or "brew failed")[-500:], "install_command": cmd}
            except Exception as exc:
                return {"ok": False, "error": str(exc), "install_command": cmd}
        return {"ok": False, "error": "Homebrew not found — download Ollama from https://ollama.com/download/mac.", "install_command": cmd}

    # Linux: try non-interactive install script (may require sudo password on some distros)
    try:
        res = subprocess.run(
            ["bash", "-c", "curl -fsSL https://ollama.com/install.sh | sh"],
            capture_output=True,
            text=True,
            timeout=300,
        )
        if res.returncode == 0 and shutil.which("ollama"):
            return start_ollama_service()
        out = ((res.stderr or "") + "\n" + (res.stdout or "")).strip()[-600:]
        return {
            "ok": False,
            "needs_manual": True,
            "error": out or "Installer requires terminal/sudo access. Run the command below in a terminal, then click Re-check.",
            "install_command": cmd,
            "ollama": check_ollama_binary_and_service(),
        }
    except Exception as exc:
        return {"ok": False, "needs_manual": True, "error": str(exc), "install_command": cmd, "ollama": check_ollama_binary_and_service()}



SYSTEMD_UNIT_NAME = "gemma-studio.service"
SYSTEMD_UNIT_PATH = Path.home() / ".config" / "systemd" / "user" / SYSTEMD_UNIT_NAME


def get_systemd_service_status() -> dict[str, Any]:
    """Return user-level systemd unit status on Linux (safe no-op elsewhere)."""
    is_linux = platform.system().lower() == "linux"
    has_systemctl = bool(shutil.which("systemctl"))
    supported = is_linux and has_systemctl
    installed = SYSTEMD_UNIT_PATH.is_file()
    enabled = False
    active = False
    if supported and installed:
        try:
            r_en = subprocess.run(
                ["systemctl", "--user", "is-enabled", SYSTEMD_UNIT_NAME],
                capture_output=True, text=True, timeout=4,
            )
            enabled = r_en.returncode == 0
        except Exception:
            pass
        try:
            r_ac = subprocess.run(
                ["systemctl", "--user", "is-active", SYSTEMD_UNIT_NAME],
                capture_output=True, text=True, timeout=4,
            )
            active = r_ac.returncode == 0 and r_ac.stdout.strip() == "active"
        except Exception:
            pass
    return {
        "supported": supported,
        "installed": installed,
        "enabled": enabled,
        "active": active,
        "unit_name": SYSTEMD_UNIT_NAME,
        "unit_path": str(SYSTEMD_UNIT_PATH),
    }


def _render_systemd_unit() -> str:
    app_dir = Path(__file__).resolve().parents[1]
    run_script = app_dir / "scripts" / "gemma-studio-run.sh"
    if run_script.is_file():
        exec_line = f"/bin/bash {run_script}"
    else:
        py_bin = shutil.which("python3") or "/usr/bin/python3"
        exec_line = f"{py_bin} -m backend.main"
    return (
        "[Unit]\n"
        "Description=Gemma Studio Local AI Backend\n"
        "After=network-online.target\n\n"
        "[Service]\n"
        "Type=simple\n"
        f"WorkingDirectory={app_dir}\n"
        f"ExecStart={exec_line}\n"
        "Restart=on-failure\n"
        "RestartSec=5\n"
        "Environment=PYTHONUNBUFFERED=1\n\n"
        "[Install]\n"
        "WantedBy=default.target\n"
    )


def configure_systemd_service(enable: bool) -> dict[str, Any]:
    """Create/enable or disable/remove the user-level gemma-studio.service unit."""
    status = get_systemd_service_status()
    if not status["supported"]:
        return {
            "ok": False,
            "supported": False,
            "error": "systemd --user is not available on this OS or environment.",
            "systemd_service": status,
        }
    try:
        if enable:
            SYSTEMD_UNIT_PATH.parent.mkdir(parents=True, exist_ok=True)
            SYSTEMD_UNIT_PATH.write_text(_render_systemd_unit(), encoding="utf-8")
            subprocess.run(["systemctl", "--user", "daemon-reload"], capture_output=True, text=True, timeout=6)
            res = subprocess.run(
                ["systemctl", "--user", "enable", SYSTEMD_UNIT_NAME],
                capture_output=True, text=True, timeout=8,
            )
            save_setup_state({"systemd_autostart": True})
            new_status = get_systemd_service_status()
            if res.returncode != 0:
                return {
                    "ok": False,
                    "error": (res.stderr or res.stdout or "Failed to enable service").strip(),
                    "systemd_service": new_status,
                }
            return {
                "ok": True,
                "message": f"Enabled {SYSTEMD_UNIT_NAME} ({SYSTEMD_UNIT_PATH}).",
                "systemd_service": new_status,
            }
        else:
            subprocess.run(
                ["systemctl", "--user", "disable", SYSTEMD_UNIT_NAME],
                capture_output=True, text=True, timeout=8,
            )
            if SYSTEMD_UNIT_PATH.is_file():
                SYSTEMD_UNIT_PATH.unlink()
            subprocess.run(["systemctl", "--user", "daemon-reload"], capture_output=True, text=True, timeout=6)
            save_setup_state({"systemd_autostart": False})
            return {
                "ok": True,
                "message": f"Disabled and removed {SYSTEMD_UNIT_NAME}.",
                "systemd_service": get_systemd_service_status(),
            }
    except Exception as exc:
        return {"ok": False, "error": str(exc), "systemd_service": get_systemd_service_status()}


def get_full_diagnostics(has_gemini_key: bool, rpc_status: dict[str, Any] | None = None, overnight: dict[str, Any] | None = None) -> dict[str, Any]:
    state = load_setup_state()
    ollama_url = str(state.get("ollama_url") or DEFAULT_OLLAMA_URL)
    ram_gb = _read_total_ram_gb()
    return {
        "ok": True,
        "version": (Path(__file__).resolve().parents[1] / "VERSION").read_text(encoding="utf-8").strip()
        if (Path(__file__).resolve().parents[1] / "VERSION").is_file() else "10.5.2",
        "hardware": {
            "os": _read_distro(),
            "platform": platform.system().lower(),
            "cpu": _read_cpu_info(),
            "ram_gb": ram_gb,
            "free_disk_gb": _read_free_disk_gb(),
            "power": _detect_battery(),
        },
        "ollama": check_ollama_binary_and_service(ollama_url),
        "recommended_models": recommend_models(ram_gb),
        "has_gemini_key": bool(has_gemini_key),
        "rpc_binaries": rpc_status or {},
        "overnight": overnight or {},
        "systemd_service": get_systemd_service_status(),
        "retested_at": datetime.now(timezone.utc).isoformat(),
        "setup_state": state,
    }
