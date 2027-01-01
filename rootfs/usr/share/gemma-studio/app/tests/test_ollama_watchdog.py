"""Lightweight pytest suite for app/backend/ollama_watchdog.py."""
from __future__ import annotations

import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1] / "app"
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from backend import ollama_watchdog as ow  # noqa: E402


def test_is_local_url_classification():
    assert ow._is_local_url("http://127.0.0.1:11434") is True
    assert ow._is_local_url("http://localhost:11434") is True
    assert ow._is_local_url("http://192.168.1.50:11434") is False


def test_configure_watchdog_toggles():
    st = ow.configure_watchdog(enabled=False, stop_owned_on_exit=False)
    assert st["enabled"] is False
    assert st["stop_owned_on_exit"] is False
    st2 = ow.configure_watchdog(enabled=True, stop_owned_on_exit=True)
    assert st2["enabled"] is True
    assert st2["stop_owned_on_exit"] is True


def test_check_and_ensure_restarts_when_down(monkeypatch):
    monkeypatch.setattr(ow, "ping_ollama", lambda url, timeout=2.0: False)
    monkeypatch.setattr(ow.shutil, "which", lambda name: "/usr/bin/ollama" if name == "ollama" else None)
    monkeypatch.setattr(ow, "_attempt_start_ollama", lambda url: {"ok": True, "method": "detached-serve", "owned": True})
    ow.configure_watchdog(enabled=True)
    before = int(ow.get_status()["restart_count"])
    after = ow.check_and_ensure_once()
    assert after["running"] is True
    assert after["owned_by_studio"] is True
    assert after["restart_count"] == before + 1
    assert after["launch_method"] == "detached-serve"


def test_status_shape():
    st = ow.get_status()
    for key in ("ok", "thread_alive", "enabled", "running", "installed", "restart_count", "owned_by_studio"):
        assert key in st
