"""Gemma Suite v12.3.4 / GemmaTurbo OS v4.3.4 — Unified Cross-Platform `gemma-doctor` Diagnostics."""
from __future__ import annotations

import importlib
import json
import os
import platform
import shutil
import socket
import sys
import time
from pathlib import Path
from typing import Any


def _check_port_open(port: int, host: str = "127.0.0.1") -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.15):
            return True
    except OSError:
        return False


def run_doctor(app_dir: Path | None = None) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []

    def add(name: str, status: str, detail: str) -> None:
        checks.append({"name": name, "status": status, "detail": detail})

    # 1. Python runtime
    py_ok = sys.version_info >= (3, 10)
    add(
        "python_runtime",
        "PASS" if py_ok else "FAIL",
        f"Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro} ({platform.system()} {platform.machine()})",
    )

    # 2. Core Python dependencies
    missing_deps: list[str] = []
    for mod in ("fastapi", "uvicorn", "httpx", "pydantic", "sqlite3"):
        try:
            importlib.import_module(mod)
        except Exception:
            missing_deps.append(mod)
    add(
        "core_dependencies",
        "PASS" if not missing_deps else "WARN",
        "All core packages present" if not missing_deps else f"Missing: {', '.join(missing_deps)}",
    )

    # 3. Shared gemma_core contract parity
    core_mods = ("contracts", "models", "keyring", "ui_mirror", "discovery_relay", "doctor")
    missing_core: list[str] = []
    for cm in core_mods:
        try:
            importlib.import_module(f"gemma_core.{cm}")
        except Exception:
            missing_core.append(cm)
    add(
        "gemma_core_parity",
        "PASS" if not missing_core else "FAIL",
        f"{len(core_mods) - len(missing_core)}/{len(core_mods)} shared modules loaded"
        + ("" if not missing_core else f" (missing: {', '.join(missing_core)})"),
    )

    # 4. Config directory & disk headroom
    cfg_dir = Path.home() / ".config/gemma-suite"
    try:
        cfg_dir.mkdir(parents=True, exist_ok=True)
        writable = os.access(cfg_dir, os.W_OK)
        free_gb = round(shutil.disk_usage(cfg_dir).free / (1024 ** 3), 2)
        add(
            "storage_and_config",
            "PASS" if writable and free_gb >= 1.0 else "WARN",
            f"{cfg_dir} writable={writable}, free={free_gb} GB",
        )
    except OSError as exc:
        add("storage_and_config", "WARN", str(exc))

    # 5. Frontend consolidated bundle check (when app_dir is provided)
    if app_dir is not None:
        fe = app_dir / "frontend"
        b_ok = (
            (fe / "gemma-studio.bundle.css").is_file()
            and (fe / "gemma-studio.bundle.js").is_file()
            and (fe / "bundle-manifest.json").is_file()
        )
        add(
            "frontend_bundle",
            "PASS" if b_ok else "WARN",
            "Consolidated CSS/JS bundle active (2 requests)" if b_ok else "Consolidated bundle missing",
        )

    # 6. Service ports snapshot (informational)
    ports = {
        "studio_8420": _check_port_open(8420),
        "mesh_node_8421": _check_port_open(8421),
        "bottom_deck_8428": _check_port_open(8428),
        "ollama_11434": _check_port_open(11434),
    }
    add("service_ports", "PASS", json.dumps(ports))

    # 7. Platform-specific runtime hints
    sys_name = platform.system().lower()
    if sys_name == "linux":
        has_cage = bool(shutil.which("cage"))
        has_inhibit = bool(shutil.which("systemd-inhibit"))
        add("platform_linux", "PASS", f"cage={has_cage}, systemd-inhibit={has_inhibit}")
    elif sys_name == "darwin":
        add("platform_macos", "PASS", f"brew={bool(shutil.which('brew'))}, arch={platform.machine()}")
    else:
        add("platform_windows", "PASS", f"os={platform.platform()}")

    fails = sum(1 for c in checks if c["status"] == "FAIL")
    warns = sum(1 for c in checks if c["status"] == "WARN")
    passes = sum(1 for c in checks if c["status"] == "PASS")
    return {
        "ok": fails == 0,
        "version": "12.3.4",
        "os_version": "4.3.4",
        "timestamp": int(time.time()),
        "summary": {"pass": passes, "warn": warns, "fail": fails},
        "checks": checks,
    }
