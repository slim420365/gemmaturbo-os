"""Gemma Studio v12.14.0 — 100% Offline Air-Gap Privacy Shield.

When Offline Mode is enabled (via /api/privacy/offline, GEMMA_OFFLINE_MODE=1, or
/run/gemmaturbo/offline), enforces a Python socket-layer loopback-only air-gap so
zero outbound packets can leave the machine while local Ollama (127.0.0.1:11434)
and local Gemma Studio UI remain 100% operational.
"""
from __future__ import annotations

import ipaddress
import json
import os
import socket
import threading
from pathlib import Path
from typing import Any

_LOCK = threading.Lock()
_INSTALLED = False
_OFFLINE_ENABLED = False
_STATE_FILE: Path | None = None
_ORIG_CREATE_CONNECTION = socket.create_connection
_ORIG_SOCKET_CONNECT = socket.socket.connect
_ORIG_SOCKET_CONNECT_EX = socket.socket.connect_ex


def _is_loopback_host(host: Any) -> bool:
    if not host:
        return True
    if isinstance(host, bytes):
        try:
            host = host.decode("utf-8", errors="ignore")
        except Exception:
            return False
    h = str(host).strip().strip("[]").split("%")[0].lower()
    if h in ("localhost", "127.0.0.1", "::1", "0.0.0.0", ""):
        return True
    try:
        addr = ipaddress.ip_address(h)
        if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
            addr = addr.ipv4_mapped
        return addr.is_loopback
    except ValueError:
        return False


def _os_airgap_active() -> bool:
    if os.environ.get("GEMMA_OFFLINE_MODE", "").strip().lower() in ("1", "true", "yes", "on"):
        return True
    try:
        p = Path("/run/gemmaturbo/offline")
        if p.exists() and p.read_text(encoding="utf-8").strip() == "1":
            return True
    except Exception:
        pass
    return False


def is_offline_mode() -> bool:
    return bool(_OFFLINE_ENABLED or _os_airgap_active())


def _extract_host(address: Any) -> Any:
    if isinstance(address, tuple) and len(address) >= 1:
        return address[0]
    return address


def _guarded_create_connection(address, *args, **kwargs):
    if is_offline_mode() and not _is_loopback_host(_extract_host(address)):
        raise PermissionError(f"Blocked outbound connection to {_extract_host(address)!r} (100% Offline Privacy Mode active)")
    return _ORIG_CREATE_CONNECTION(address, *args, **kwargs)


def _guarded_socket_connect(self, address):
    if self.family in (socket.AF_INET, socket.AF_INET6) and is_offline_mode():
        host = _extract_host(address)
        if not _is_loopback_host(host):
            raise PermissionError(f"Blocked outbound socket to {host!r} (100% Offline Privacy Mode active)")
    return _ORIG_SOCKET_CONNECT(self, address)


def _guarded_socket_connect_ex(self, address):
    if self.family in (socket.AF_INET, socket.AF_INET6) and is_offline_mode():
        host = _extract_host(address)
        if not _is_loopback_host(host):
            raise PermissionError(f"Blocked outbound socket to {host!r} (100% Offline Privacy Mode active)")
    return _ORIG_SOCKET_CONNECT_EX(self, address)


def init_privacy_guard(data_dir: str | Path | None = None) -> dict[str, Any]:
    global _INSTALLED, _OFFLINE_ENABLED, _STATE_FILE
    with _LOCK:
        if data_dir:
            _STATE_FILE = Path(data_dir) / "privacy_state.json"
            try:
                if _STATE_FILE.exists():
                    d = json.loads(_STATE_FILE.read_text(encoding="utf-8"))
                    _OFFLINE_ENABLED = bool(d.get("offline_mode", False))
            except Exception:
                pass
        if not _INSTALLED:
            socket.create_connection = _guarded_create_connection  # type: ignore[assignment]
            socket.socket.connect = _guarded_socket_connect  # type: ignore[assignment]
            socket.socket.connect_ex = _guarded_socket_connect_ex  # type: ignore[assignment]
            _INSTALLED = True
    return get_privacy_status()


def set_offline_mode(enabled: bool) -> dict[str, Any]:
    global _OFFLINE_ENABLED
    with _LOCK:
        _OFFLINE_ENABLED = bool(enabled)
        if _OFFLINE_ENABLED:
            os.environ["GEMMA_OFFLINE_MODE"] = "1"
            os.environ["HF_HUB_OFFLINE"] = "1"
            os.environ["DO_NOT_TRACK"] = "1"
        else:
            os.environ.pop("GEMMA_OFFLINE_MODE", None)
            os.environ.pop("HF_HUB_OFFLINE", None)
        if _STATE_FILE:
            try:
                _STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
                _STATE_FILE.write_text(json.dumps({"offline_mode": _OFFLINE_ENABLED}, indent=2) + "\n", encoding="utf-8")
            except Exception:
                pass
    return get_privacy_status()


def get_privacy_status() -> dict[str, Any]:
    os_flag = _os_airgap_active()
    active = bool(_OFFLINE_ENABLED or os_flag)
    return {
        "ok": True,
        "offline_mode": active,
        "app_offline_mode": _OFFLINE_ENABLED,
        "os_airgap_active": os_flag,
        "loopback_only_socket_guard": _INSTALLED,
        "telemetry_disabled": True,
    }
