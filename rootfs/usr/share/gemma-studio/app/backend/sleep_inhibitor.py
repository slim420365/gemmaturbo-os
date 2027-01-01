"""Cross-platform OS sleep/suspend inhibitor & overnight readiness diagnostics (v10.5.2).

Allows displays to turn off while local AI generations and tool installs finish overnight.
"""
from __future__ import annotations

import atexit
import os
import platform
import shutil
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

_LOCK = threading.Lock()
_REF_COUNT = 0
_PROC: subprocess.Popen[bytes] | None = None
_WIN_ACTIVE = False


def _start_os_inhibit() -> None:
    global _PROC, _WIN_ACTIVE
    try:
        if sys.platform.startswith("linux"):
            if shutil.which("systemd-inhibit"):
                _PROC = subprocess.Popen(
                    [
                        "systemd-inhibit",
                        "--what=sleep:idle",
                        "--who=Gemma Studio",
                        "--why=Active local AI generation or tool installation",
                        "--mode=block",
                        "sh",
                        "-c",
                        f"while kill -0 {os.getpid()} 2>/dev/null; do sleep 5; done",
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
        elif sys.platform == "darwin":
            if shutil.which("caffeinate"):
                _PROC = subprocess.Popen(
                    ["caffeinate", "-i", "-s", "-w", str(os.getpid())],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
        elif sys.platform == "win32":
            import ctypes
            ES_CONTINUOUS = 0x80000000
            ES_SYSTEM_REQUIRED = 0x00000001
            ES_AWAYMODE_REQUIRED = 0x00000040
            ctypes.windll.kernel32.SetThreadExecutionState(
                ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_AWAYMODE_REQUIRED
            )
            _WIN_ACTIVE = True
    except Exception:
        pass


def _stop_os_inhibit() -> None:
    global _PROC, _WIN_ACTIVE
    try:
        if _PROC is not None:
            try:
                _PROC.terminate()
                _PROC.wait(timeout=2)
            except Exception:
                try:
                    _PROC.kill()
                except Exception:
                    pass
            _PROC = None
        if _WIN_ACTIVE and sys.platform == "win32":
            import ctypes
            ES_CONTINUOUS = 0x80000000
            ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)
            _WIN_ACTIVE = False
    except Exception:
        pass


def acquire() -> None:
    """Increment active job count and prevent OS sleep/suspend (screen can still turn off)."""
    global _REF_COUNT
    with _LOCK:
        _REF_COUNT += 1
        if _REF_COUNT == 1:
            _start_os_inhibit()


def release() -> None:
    """Decrement active job count and restore normal OS sleep behavior when idle."""
    global _REF_COUNT
    with _LOCK:
        if _REF_COUNT <= 0:
            _REF_COUNT = 0
            return
        _REF_COUNT -= 1
        if _REF_COUNT == 0:
            _stop_os_inhibit()


def is_active() -> bool:
    with _LOCK:
        return _REF_COUNT > 0


def active_count() -> int:
    with _LOCK:
        return _REF_COUNT


def _detect_ac_power() -> bool | None:
    """Best-effort AC power detection. Returns True (AC), False (battery), or None (unknown/desktop)."""
    try:
        if sys.platform.startswith("linux"):
            ps_root = Path("/sys/class/power_supply")
            if ps_root.exists():
                found_mains = False
                for entry in ps_root.iterdir():
                    t_file = entry / "type"
                    o_file = entry / "online"
                    if t_file.exists() and o_file.exists():
                        p_type = t_file.read_text(encoding="utf-8", errors="ignore").strip().lower()
                        if p_type in ("mains", "ac"):
                            found_mains = True
                            if o_file.read_text(encoding="utf-8", errors="ignore").strip() == "1":
                                return True
                if found_mains:
                    return False
                return None
        elif sys.platform == "darwin":
            if shutil.which("pmset"):
                out = subprocess.check_output(["pmset", "-g", "batt"], text=True, timeout=3)
                low = out.lower()
                if "ac power" in low:
                    return True
                if "battery power" in low:
                    return False
        elif sys.platform == "win32":
            import ctypes
            class _SysPower(ctypes.Structure):
                _fields_ = [
                    ("ACLineStatus", ctypes.c_byte),
                    ("BatteryFlag", ctypes.c_byte),
                    ("BatteryLifePercent", ctypes.c_byte),
                    ("SystemStatusFlag", ctypes.c_byte),
                    ("BatteryLifeTime", ctypes.c_ulong),
                    ("BatteryFullLifeTime", ctypes.c_ulong),
                ]
            st = _SysPower()
            if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(st)):
                if st.ACLineStatus == 1:
                    return True
                if st.ACLineStatus == 0:
                    return False
    except Exception:
        pass
    return None


def _check_gnome_ac_suspend() -> tuple[bool, str | None]:
    """Return (available, sleep_inactive_ac_type) for GNOME Linux desktops."""
    if not (sys.platform.startswith("linux") and shutil.which("gsettings")):
        return False, None
    try:
        out = subprocess.check_output(
            ["gsettings", "get", "org.gnome.settings-daemon.plugins.power", "sleep-inactive-ac-type"],
            text=True,
            timeout=3,
            stderr=subprocess.DEVNULL,
        ).strip().strip("'\"")
        return True, out
    except Exception:
        return False, None


def _os_gui_hint() -> str:
    if sys.platform == "win32":
        return "Settings → System → Power & battery → Screen and sleep → When plugged in, sleep: Never"
    if sys.platform == "darwin":
        return "System Settings → Battery / Energy → Prevent automatic sleeping when the display is off: On"
    return "Settings → Power → Power Saving → Automatic Suspend (Plugged In): Off"


def check_overnight_readiness() -> dict[str, Any]:
    """Cross-platform readiness check for uninterrupted Deep Think & overnight runs."""
    os_name = platform.system() or sys.platform
    inhibitor_available = False
    inhibitor_label = "None detected"
    if sys.platform.startswith("linux"):
        if shutil.which("systemd-inhibit"):
            inhibitor_available = True
            inhibitor_label = "systemd-inhibit (sleep:idle block)"
        else:
            inhibitor_label = "systemd-inhibit not found"
    elif sys.platform == "darwin":
        if shutil.which("caffeinate"):
            inhibitor_available = True
            inhibitor_label = "macOS caffeinate (-i -s)"
        else:
            inhibitor_label = "caffeinate not found"
    elif sys.platform == "win32":
        inhibitor_available = True
        inhibitor_label = "Windows Away Mode (SetThreadExecutionState)"

    on_ac = _detect_ac_power()
    gnome_ok, gnome_ac_type = _check_gnome_ac_suspend()
    auto_suspend_risk = bool(gnome_ok and gnome_ac_type and gnome_ac_type != "nothing")
    fix_supported = bool(gnome_ok)

    reasons: list[str] = []
    if not inhibitor_available:
        reasons.append("OS sleep inhibitor unavailable")
    if on_ac is False:
        reasons.append("running on battery power")
    if auto_suspend_risk:
        reasons.append(f"GNOME AC auto-suspend is set to '{gnome_ac_type}'")

    if not reasons:
        status = "green"
        headline = "Overnight Ready"
        detail = (
            f"{inhibitor_label} ready and Ollama keep_alive=-1 is sent on every request. "
            "Your screen can turn off safely during long runs."
        )
    else:
        status = "yellow"
        headline = "May pause on sleep"
        detail = (
            f"Heads-up: {'; '.join(reasons)}. Short prompts are fine, but overnight Deep Think "
            "runs could pause if the OS forces sleep or the lid closes."
        )

    return {
        "status": status,
        "headline": headline,
        "detail": detail,
        "os": os_name,
        "inhibitor_available": inhibitor_available,
        "inhibitor_label": inhibitor_label,
        "on_ac_power": on_ac,
        "auto_suspend_risk": auto_suspend_risk,
        "gnome_ac_sleep_type": gnome_ac_type,
        "fix_supported": fix_supported,
        "os_gui_path": _os_gui_hint(),
        "keep_alive_default": -1,
        "active_inhibits": active_count(),
    }


def apply_overnight_fix() -> dict[str, Any]:
    """Safely disable AC auto-suspend where supported without requiring sudo."""
    gnome_ok, _ = _check_gnome_ac_suspend()
    if gnome_ok:
        try:
            subprocess.check_call(
                ["gsettings", "set", "org.gnome.settings-daemon.plugins.power", "sleep-inactive-ac-type", "nothing"],
                timeout=5,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            subprocess.check_call(
                ["gsettings", "set", "org.gnome.settings-daemon.plugins.power", "sleep-inactive-ac-timeout", "0"],
                timeout=5,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return {
                "ok": True,
                "message": "Disabled automatic suspend on AC power. Your screen-off timeout is untouched.",
                "readiness": check_overnight_readiness(),
            }
        except Exception as exc:
            return {
                "ok": False,
                "fallback": "open_settings",
                "message": f"Could not update GNOME power setting automatically: {exc}",
                "readiness": check_overnight_readiness(),
            }
    return {
        "ok": False,
        "fallback": "open_settings",
        "message": f"Please adjust this in Power Settings: {_os_gui_hint()}",
        "readiness": check_overnight_readiness(),
    }


def open_power_settings() -> dict[str, Any]:
    """Open the native OS Power Settings panel so users never need terminal commands."""
    try:
        if sys.platform == "win32":
            os.startfile("ms-settings:powersleep")  # type: ignore[attr-defined]
            return {"ok": True, "message": "Opened Windows Power & battery settings."}
        if sys.platform == "darwin":
            subprocess.Popen(
                ["open", "x-apple.systempreferences:com.apple.Battery-Settings.extension"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return {"ok": True, "message": "Opened macOS Battery / Energy settings."}
        if shutil.which("gnome-control-center"):
            subprocess.Popen(
                ["gnome-control-center", "power"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return {"ok": True, "message": "Opened GNOME Power settings."}
        if shutil.which("systemsettings"):
            _in_gamemode = bool(
                os.environ.get("GAMESCOPE_WAYLAND_DISPLAY")
                or os.environ.get("SteamGamepadUI")
                or os.environ.get("STEAM_DECK")
            )
            _pd_active = False
            if not _in_gamemode and shutil.which("systemctl"):
                try:
                    _r = subprocess.run(
                        ["systemctl", "--user", "is-active", "plasma-powerdevil"],
                        capture_output=True, text=True, timeout=2,
                    )
                    _pd_active = (_r.returncode == 0 and _r.stdout.strip() == "active")
                except Exception:
                    _pd_active = False
            if _in_gamemode or not _pd_active:
                return {
                    "ok": True,
                    "message": (
                        "Steam / Bazzite Game Mode detected (KDE Power Management service is inactive in Game Mode). "
                        "Press the Quick Access button (•••) → Power/Battery to adjust sleep, or keep Gemma Studio's built-in Keep-Awake inhibitor enabled."
                    ),
                }
            subprocess.Popen(
                ["systemsettings", "kcm_powerdevilprofilesconfig"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return {"ok": True, "message": "Opened KDE Power settings."}
    except Exception as exc:
        return {"ok": False, "message": f"Could not launch Power Settings ({exc}). Open: {_os_gui_hint()}"}
    return {"ok": False, "message": f"Open manually: {_os_gui_hint()}"}


atexit.register(_stop_os_inhibit)
