"""Gemma Studio v12.3.4 — GemmaTurbo OS v4.3.4 Handheld & Clamshell Accelerator Bridge."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

CTL_PATH = Path.home() / ".local/share/gemma-node/arm64-os/gemmaturbo-ctl.sh"
STATE_FILE = Path("/tmp/gemmaturbo-mode.state")
ACC_FILE = Path("/tmp/gemmaturbo-accelerator.json")


def get_handheld_status() -> dict[str, Any]:
    is_gt = bool(os.environ.get("GEMMATURBO_OS") == "1" or CTL_PATH.is_file())
    mode = os.environ.get("GEMMATURBO_MODE", "").strip()
    if not mode and STATE_FILE.is_file():
        try:
            mode = STATE_FILE.read_text(encoding="utf-8").strip()
        except Exception:
            mode = "desktop"
    if not mode:
        mode = "workstation" if is_gt else "desktop"

    acc_info: dict[str, Any] = {}
    if ACC_FILE.is_file():
        try:
            acc_info = json.loads(ACC_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass

    return {
        "ok": True,
        "studio_version": "12.3.4",
        "gemmaturbo_os_version": "4.3.4",
        "is_gemmaturbo": is_gt,
        "mode": mode,
        "ctl_available": CTL_PATH.is_file(),
        "accelerator": acc_info,
        "usb_ncm_host": "10.88.0.2",
        "bottom_deck_url": "http://127.0.0.1:8428",
    }


def trigger_handheld_mode(target_mode: str) -> dict[str, Any]:
    target = (target_mode or "").strip().lower()
    if target not in ("game", "workstation", "accelerator"):
        return {"ok": False, "error": f"Unsupported mode: {target_mode}"}
    if not CTL_PATH.is_file():
        return {"ok": False, "error": "GemmaTurbo OS v4.3.4 orchestrator not installed on this device."}
    try:
        subprocess.Popen(["sh", str(CTL_PATH), target], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"ok": True, "mode": target, "message": f"Switching to {target} mode..."}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
