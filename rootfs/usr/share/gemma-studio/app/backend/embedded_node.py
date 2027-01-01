"""Gemma Studio v8.6.0 — Embedded LAN Node Agent Supervisor.

Starts mesh-node/gemma_node_agent.py inside Gemma Studio by default so every
computer with Gemma Studio installed automatically joins the LAN discovery pool
(advertising _gemma-node._tcp on port 8790) without launching a separate script.
If an external node agent is already listening on the port, it leaves it alone.
"""
from __future__ import annotations

import atexit
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

from . import compute_mesh

_LOCK = threading.Lock()
_NODE_PROC: subprocess.Popen[Any] | None = None
_AVAHI_PROC: subprocess.Popen[Any] | None = None
_STARTED_AT: float = 0.0
_LAST_ERROR: str = ""
_EXTERNAL_DETECTED: bool = False

AGENT_SCRIPT = Path(__file__).resolve().parents[2] / "mesh-node" / "gemma_node_agent.py"
DEFAULT_PORT = 8790


def _port_open(host: str, port: int, timeout: float = 0.35) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _ensure_defaults() -> dict[str, Any]:
    cfg = compute_mesh._ensure_config()
    if "share_local_node" not in cfg:
        cfg["share_local_node"] = True
        compute_mesh._save_config(cfg)
    if "local_node_mode" not in cfg:
        cfg["local_node_mode"] = "offload"
        compute_mesh._save_config(cfg)
    return cfg


def start_local_node(force: bool = False) -> dict[str, Any]:
    """Start the bundled node agent if enabled (or forced) and not already running."""
    global _NODE_PROC, _AVAHI_PROC, _STARTED_AT, _LAST_ERROR, _EXTERNAL_DETECTED
    cfg = _ensure_defaults()
    if not force and not cfg.get("share_local_node", True):
        return status()

    with _LOCK:
        if _NODE_PROC is not None and _NODE_PROC.poll() is None:
            return _status_locked(cfg)

        port = int(cfg.get("local_node_port") or DEFAULT_PORT)
        if _port_open("127.0.0.1", port):
            _EXTERNAL_DETECTED = True
            _LAST_ERROR = ""
            return _status_locked(cfg)

        _EXTERNAL_DETECTED = False
        if not AGENT_SCRIPT.is_file():
            _LAST_ERROR = f"Node agent script not found: {AGENT_SCRIPT}"
            return _status_locked(cfg)

        name = str(cfg.get("local_node_name") or socket.gethostname()).strip() or "GemmaNode"
        mode = str(cfg.get("local_node_mode") or "offload").strip()
        if mode not in ("offload", "pool", "standalone", "idle"):
            mode = "offload"
        token = str(cfg.get("pairing_token") or "")

        cmd = [
            sys.executable,
            str(AGENT_SCRIPT),
            "--name", name,
            "--mode", mode,
            "--port", str(port),
            "--token", token,
        ]
        try:
            _NODE_PROC = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=os.environ.copy(),
            )
            _STARTED_AT = time.time()
            _LAST_ERROR = ""
        except Exception as exc:
            _NODE_PROC = None
            _LAST_ERROR = str(exc)
            return _status_locked(cfg)

        # Advertise via mDNS on Linux when avahi-publish is available
        if shutil.which("avahi-publish") and (_AVAHI_PROC is None or _AVAHI_PROC.poll() is not None):
            try:
                _AVAHI_PROC = subprocess.Popen(
                    ["avahi-publish", "-s", name, "_gemma-node._tcp", str(port)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except Exception:
                _AVAHI_PROC = None

        return _status_locked(cfg)


def stop_local_node() -> dict[str, Any]:
    """Gracefully terminate the embedded node agent and mDNS advertisement."""
    global _NODE_PROC, _AVAHI_PROC
    with _LOCK:
        for proc in (_AVAHI_PROC, _NODE_PROC):
            if proc is not None and proc.poll() is None:
                try:
                    proc.terminate()
                    proc.wait(timeout=2.0)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
        _AVAHI_PROC = None
        _NODE_PROC = None
        return _status_locked(_ensure_defaults())


def set_local_node_config(*, enabled: bool | None = None, mode: str | None = None, name: str | None = None) -> dict[str, Any]:
    """Persist embedded node settings and start/stop immediately."""
    cfg = _ensure_defaults()
    if enabled is not None:
        cfg["share_local_node"] = bool(enabled)
    if mode is not None and mode in ("offload", "pool", "standalone", "idle"):
        cfg["local_node_mode"] = mode
    if name is not None and name.strip():
        cfg["local_node_name"] = name.strip()
    compute_mesh._save_config(cfg)

    if cfg.get("share_local_node", True):
        if mode is not None or name is not None:
            stop_local_node()
        return start_local_node(force=True)
    return stop_local_node()


def _status_locked(cfg: dict[str, Any]) -> dict[str, Any]:
    port = int(cfg.get("local_node_port") or DEFAULT_PORT)
    running_internal = _NODE_PROC is not None and _NODE_PROC.poll() is None
    return {
        "enabled": bool(cfg.get("share_local_node", True)),
        "running": running_internal or _EXTERNAL_DETECTED,
        "managed_by_studio": running_internal,
        "already_running_external": _EXTERNAL_DETECTED and not running_internal,
        "pid": _NODE_PROC.pid if running_internal and _NODE_PROC is not None else None,
        "port": port,
        "mode": str(cfg.get("local_node_mode") or "offload"),
        "name": str(cfg.get("local_node_name") or socket.gethostname()),
        "mdns_service": "_gemma-node._tcp",
        "avahi_advertising": _AVAHI_PROC is not None and _AVAHI_PROC.poll() is None,
        "started_at": _STARTED_AT if running_internal else None,
        "last_error": _LAST_ERROR,
    }


def status() -> dict[str, Any]:
    with _LOCK:
        return _status_locked(_ensure_defaults())


atexit.register(stop_local_node)
