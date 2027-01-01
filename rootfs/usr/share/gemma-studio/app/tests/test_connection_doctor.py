"""Lightweight pytest suite for app/backend/connection_doctor.py."""
from __future__ import annotations

import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1] / "app"
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from backend import connection_doctor as cd  # noqa: E402


def test_detect_lan_ip_returns_string():
    ip = cd.detect_lan_ip()
    assert isinstance(ip, str) and len(ip.split(".")) == 4


def test_detect_ventoy_mounts_returns_list():
    mounts = cd.detect_ventoy_mounts()
    assert isinstance(mounts, list)


def test_check_tcp_port_closed_returns_false():
    assert cd.check_tcp_port("127.0.0.1", 1, timeout=0.2) is False


def test_run_connection_doctor_structure(monkeypatch):
    monkeypatch.setattr(cd, "_ping_http", lambda url, timeout=1.8: (True, 200))
    monkeypatch.setattr(cd, "find_ollama_binary", lambda: "/usr/bin/ollama")
    monkeypatch.setattr(cd, "detect_ventoy_mounts", lambda: [])
    res = cd.run_connection_doctor(
        ollama_url="http://127.0.0.1:11434",
        watchdog_status={"thread_alive": True, "enabled": True, "restart_count": 1},
        account_status={"vault_exists": True, "cipher_backend": "aes-256-gcm", "sync_folder": ""},
        rpc_status={"platform": "linux-x64", "rpc_server": {"found": False}, "llama_server": {"found": False}},
        has_gemini_key=True,
    )
    assert res["ok"] is True
    assert res["summary"]["total"] == len(res["checks"])
    assert any(c["id"] == "ollama" and c["status"] == "ok" for c in res["checks"])
    assert any(c["id"] == "ollama_watchdog" and c["status"] == "ok" for c in res["checks"])
    assert any(c["id"] == "ventoy_usb" and c["status"] == "info" for c in res["checks"])
