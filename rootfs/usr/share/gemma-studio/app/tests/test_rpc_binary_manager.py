"""Lightweight pytest suite for app/backend/rpc_binary_manager.py."""
from __future__ import annotations

import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1] / "app"
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from backend import rpc_binary_manager as rbm  # noqa: E402


def test_detect_os_profile_has_expected_keys():
    prof = rbm.detect_os_profile()
    assert "os" in prof
    assert "arch" in prof
    assert "distro" in prof


def test_is_shared_lib_detection():
    assert rbm._is_shared_lib("libggml.so") is True
    assert rbm._is_shared_lib("libggml-cpu.so.0") is True
    assert rbm._is_shared_lib("ggml.dll") is True
    assert rbm._is_shared_lib("rpc-server") is False


def test_choose_best_asset_prefers_matching_linux_cpu():
    prof = {"os": "linux", "arch": "x64", "distro": "fedora", "id_like": ["rhel"], "platform_key": "linux-x64"}
    assets = [
        {"name": "llama-b5000-bin-win-cpu-x64.zip", "browser_download_url": "https://example/win.zip"},
        {"name": "llama-b5000-bin-ubuntu-x64.tar.gz", "browser_download_url": "https://example/ubuntu.tar.gz"},
        {"name": "llama-b5000-bin-macos-arm64.tar.gz", "browser_download_url": "https://example/mac.tar.gz"},
    ]
    best, candidates = rbm._choose_best_asset(assets, prof)
    assert best is not None
    assert "ubuntu-x64" in best["name"]
    assert len(candidates) >= 1
