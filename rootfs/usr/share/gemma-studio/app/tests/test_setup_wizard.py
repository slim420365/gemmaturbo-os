"""Lightweight pytest suite for app/backend/setup_wizard.py."""
from __future__ import annotations

import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1] / "app"
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from backend import setup_wizard as sw  # noqa: E402


def test_recommend_models_by_ram():
    low = sw.recommend_models(8.0)
    assert next(m for m in low if m["name"] == "gemma3:1b")["recommended"] is True

    mid = sw.recommend_models(16.0)
    assert next(m for m in mid if m["name"] == "gemma3:4b")["recommended"] is True

    high = sw.recommend_models(32.0)
    assert next(m for m in high if m["name"] == "gemma3:12b")["recommended"] is True


def test_setup_state_roundtrip(tmp_path, monkeypatch):
    state_file = tmp_path / "initial_setup.json"
    monkeypatch.setattr(sw, "SETUP_STATE_PATH", state_file)
    default_state = sw.load_setup_state()
    assert default_state["wizard_completed"] is False

    saved = sw.save_setup_state({"wizard_completed": True, "skipped_steps": ["mesh"]})
    assert saved["wizard_completed"] is True
    assert saved["skipped_steps"] == ["mesh"]
    assert state_file.is_file()

    reloaded = sw.load_setup_state()
    assert reloaded["wizard_completed"] is True
    assert "updated_at" in reloaded


def test_get_ollama_install_command_nonempty():
    cmd = sw.get_ollama_install_command()
    assert isinstance(cmd, str) and len(cmd) > 5


def test_systemd_service_status_shape():
    status = sw.get_systemd_service_status()
    assert set(("supported", "installed", "enabled", "active", "unit_name", "unit_path")).issubset(status.keys())
    assert status["unit_name"] == "gemma-studio.service"


def test_full_diagnostics_includes_systemd_and_timestamp(tmp_path, monkeypatch):
    monkeypatch.setattr(sw, "SETUP_STATE_PATH", tmp_path / "initial_setup.json")
    monkeypatch.setattr(
        sw,
        "check_ollama_binary_and_service",
        lambda url=sw.DEFAULT_OLLAMA_URL: {
            "installed": False, "binary_path": "", "url": url,
            "running": False, "models": [], "model_count": 0,
            "error": "offline", "install_command": sw.get_ollama_install_command(),
        },
    )
    diag = sw.get_full_diagnostics(has_gemini_key=True, rpc_status={}, overnight={})
    assert diag["ok"] is True
    assert diag["has_gemini_key"] is True
    assert "systemd_service" in diag
    assert "retested_at" in diag
