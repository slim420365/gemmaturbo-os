"""Gemma Studio v10.5.2 — Ollama Keep-Alive Watchdog & Auto-Launcher.

Ensures Ollama automatically starts the moment Gemma Studio opens and stays
alive in the background for the entire session (preventing unexpected stops
after sleep/suspend, terminal close, or handheld OOM kills on devices like
Linux desktops, laptops & handhelds).

Lifecycle:
  - `start_watchdog(ollama_url)` starts a daemon thread and triggers an
    immediate initial start/check if Ollama is installed and not responding.
  - Every `check_interval_s` seconds (default 10s), verifies `/api/tags`.
  - If unreachable and enabled, tries:
      1. `systemctl --user start ollama` (Linux)
      2. `systemctl --no-ask-password start ollama` (Linux, strictly non-interactive — never pops Polkit/sudo)
      3. Detached `ollama serve` (`start_new_session=True`, DEVNULL stdio)
  - On Gemma Studio shutdown (`stop_watchdog()`), stops the thread and only
    terminates `ollama serve` if Gemma Studio itself spawned it AND
    `stop_owned_on_exit` is True.
"""
from __future__ import annotations

import json
import platform
import shutil
import subprocess
import threading
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"
DEFAULT_INTERVAL_S = 10.0

_LOCK = threading.Lock()
_STOP_EVENT = threading.Event()
_THREAD: threading.Thread | None = None
_SPAWNED_PROC: subprocess.Popen[bytes] | None = None

_STATE: dict[str, Any] = {
    "enabled": True,
    "stop_owned_on_exit": True,
    "ollama_url": DEFAULT_OLLAMA_URL,
    "running": False,
    "installed": False,
    "owned_by_studio": False,
    "check_interval_s": DEFAULT_INTERVAL_S,
    "restart_count": 0,
    "last_check_at": "",
    "last_restart_at": "",
    "last_error": "",
    "launch_method": "",
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _is_local_url(url: str) -> bool:
    u = str(url or "").lower()
    return "127.0.0.1" in u or "localhost" in u or "[::1]" in u


def ping_ollama(url: str = DEFAULT_OLLAMA_URL, timeout: float = 2.0) -> bool:
    clean = (url or DEFAULT_OLLAMA_URL).rstrip("/")
    req = urllib.request.Request(
        f"{clean}/api/tags",
        headers={"User-Agent": "Gemma-Studio-Watchdog/10.5.2"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def _attempt_start_ollama(url: str = DEFAULT_OLLAMA_URL) -> dict[str, Any]:
    """Start local Ollama via systemd (preferred) or detached `ollama serve`."""
    global _SPAWNED_PROC
    if not _is_local_url(url):
        return {"ok": False, "method": "remote", "error": f"Remote Ollama URL ({url}) is managed externally."}

    binary = shutil.which("ollama")
    if not binary:
        return {"ok": False, "method": "missing", "error": "Ollama binary not found in PATH."}

    # 1. Prefer Linux systemd user/system service when available
    if platform.system().lower() == "linux" and shutil.which("systemctl"):
        for method, cmd in (
            ("systemd-user", ["systemctl", "--user", "start", "ollama"]),
            ("systemd-system", ["systemctl", "--no-ask-password", "start", "ollama"]),
        ):
            try:
                res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
                if res.returncode == 0:
                    for _ in range(12):
                        if ping_ollama(url, timeout=1.5):
                            return {"ok": True, "method": method, "owned": False}
                        time.sleep(0.5)
            except Exception:
                pass

    # 2. Fallback: detached `ollama serve` (survives terminal close / SIGHUP)
    try:
        proc = subprocess.Popen(
            [binary, "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
        _SPAWNED_PROC = proc
        for _ in range(16):
            if ping_ollama(url, timeout=1.5):
                return {"ok": True, "method": "detached-serve", "owned": True}
            time.sleep(0.5)
        return {"ok": False, "method": "detached-serve", "owned": True, "error": "Spawned ollama serve, waiting for :11434."}
    except Exception as exc:
        return {"ok": False, "method": "detached-serve", "owned": False, "error": str(exc)}


def _read_configured_ollama_url() -> str:
    state_file = Path.home() / ".gemma-studio" / "initial_setup.json"
    if state_file.is_file():
        try:
            data = json.loads(state_file.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("ollama_url"):
                return str(data["ollama_url"]).strip().rstrip("/")
        except Exception:
            pass
    return DEFAULT_OLLAMA_URL


def check_and_ensure_once() -> dict[str, Any]:
    """Single watchdog tick: ping Ollama, restart if enabled and down."""
    with _LOCK:
        enabled = bool(_STATE["enabled"])
        url = str(_STATE["ollama_url"] or DEFAULT_OLLAMA_URL)

    installed = bool(shutil.which("ollama"))
    running = ping_ollama(url, timeout=2.0)
    restarted = False
    err = ""
    method = ""
    owned = bool(_STATE["owned_by_studio"])

    if not running and enabled and installed and _is_local_url(url):
        res = _attempt_start_ollama(url)
        running = bool(res.get("ok"))
        method = str(res.get("method") or "")
        if "owned" in res:
            owned = bool(res["owned"])
        if running:
            restarted = True
        else:
            err = str(res.get("error") or "Ollama failed to respond.")
    elif not running and not installed and _is_local_url(url):
        err = "Ollama is not installed yet."

    with _LOCK:
        _STATE["installed"] = installed
        _STATE["running"] = running
        _STATE["owned_by_studio"] = owned if running else False
        _STATE["last_check_at"] = _now_iso()
        if method:
            _STATE["launch_method"] = method
        if restarted:
            _STATE["restart_count"] = int(_STATE["restart_count"]) + 1
            _STATE["last_restart_at"] = _now_iso()
            _STATE["last_error"] = ""
        elif err:
            _STATE["last_error"] = err
        elif running:
            _STATE["last_error"] = ""
        return dict(_STATE)


def _watchdog_loop() -> None:
    while not _STOP_EVENT.is_set():
        try:
            check_and_ensure_once()
        except Exception as exc:
            with _LOCK:
                _STATE["last_error"] = str(exc)
        with _LOCK:
            interval = max(3.0, float(_STATE["check_interval_s"] or DEFAULT_INTERVAL_S))
        _STOP_EVENT.wait(interval)


def start_watchdog(ollama_url: str = "", interval_s: float = DEFAULT_INTERVAL_S) -> dict[str, Any]:
    """Start the background Ollama keep-alive watchdog (idempotent)."""
    global _THREAD
    url = (ollama_url or _read_configured_ollama_url()).strip().rstrip("/")
    with _LOCK:
        _STATE["ollama_url"] = url
        _STATE["check_interval_s"] = max(3.0, float(interval_s))
        if _THREAD is not None and _THREAD.is_alive():
            return dict(_STATE)
        _STOP_EVENT.clear()
        _THREAD = threading.Thread(target=_watchdog_loop, name="ollama-watchdog", daemon=True)
        _THREAD.start()
        return dict(_STATE)


def stop_watchdog(stop_owned: bool | None = None) -> dict[str, Any]:
    """Stop the watchdog thread and optionally terminate Studio-owned `ollama serve`."""
    global _THREAD, _SPAWNED_PROC
    _STOP_EVENT.set()
    if _THREAD is not None and _THREAD.is_alive():
        _THREAD.join(timeout=2.0)
    _THREAD = None

    with _LOCK:
        should_stop = bool(_STATE["stop_owned_on_exit"]) if stop_owned is None else bool(stop_owned)
        owned = bool(_STATE["owned_by_studio"])
    if should_stop and owned and _SPAWNED_PROC is not None:
        try:
            _SPAWNED_PROC.terminate()
            _SPAWNED_PROC.wait(timeout=3.0)
        except Exception:
            try:
                _SPAWNED_PROC.kill()
            except Exception:
                pass
        _SPAWNED_PROC = None
        with _LOCK:
            _STATE["owned_by_studio"] = False
            _STATE["running"] = False
    return get_status()


def configure_watchdog(enabled: bool | None = None, stop_owned_on_exit: bool | None = None) -> dict[str, Any]:
    with _LOCK:
        if enabled is not None:
            _STATE["enabled"] = bool(enabled)
        if stop_owned_on_exit is not None:
            _STATE["stop_owned_on_exit"] = bool(stop_owned_on_exit)
        return dict(_STATE)


def get_status() -> dict[str, Any]:
    with _LOCK:
        return {
            "ok": True,
            "thread_alive": bool(_THREAD is not None and _THREAD.is_alive()),
            **dict(_STATE),
        }
