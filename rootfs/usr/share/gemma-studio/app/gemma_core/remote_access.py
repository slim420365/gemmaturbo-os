"""Gemma Suite v12.3.4 / GemmaTurbo OS v4.3.4 — Tailscale & Remote Anywhere Mobile Data Helper."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

REMOTE_CFG_PATH = Path.home() / ".config/gemma-suite/remote-access.json"


def detect_tailscale_ip() -> str:
    """Detect local Tailscale IPv4 (100.x.y.z) without blocking or failing if Tailscale isn't installed."""
    env_ts = (os.environ.get("GEMMA_TAILSCALE_IP") or "").strip()
    if env_ts:
        return env_ts
    ts_bin = shutil.which("tailscale")
    if ts_bin:
        try:
            r = subprocess.run([ts_bin, "ip", "-4"], capture_output=True, text=True, timeout=1.5)
            if r.returncode == 0:
                for line in r.stdout.splitlines():
                    ip = line.strip()
                    if ip.startswith("100."):
                        return ip
        except Exception:
            pass
    # Fallback: check saved config
    if REMOTE_CFG_PATH.is_file():
        try:
            cfg = json.loads(REMOTE_CFG_PATH.read_text(encoding="utf-8"))
            saved = (cfg.get("tailscale_ip") or "").strip()
            if saved:
                return saved
        except Exception:
            pass
    return ""


def get_remote_access_config(port: int = 8420) -> dict[str, Any]:
    saved: dict[str, Any] = {}
    if REMOTE_CFG_PATH.is_file():
        try:
            saved = json.loads(REMOTE_CFG_PATH.read_text(encoding="utf-8"))
        except Exception:
            saved = {}
    ts_ip = detect_tailscale_ip()
    env_url = (os.environ.get("GEMMA_TAILSCALE_URL") or "").strip()
    custom_url = (saved.get("custom_remote_url") or "").strip()
    tailscale_url = env_url or custom_url or (f"http://{ts_ip}:{port}" if ts_ip else "")
    return {
        "ok": True,
        "tailscale_installed": bool(shutil.which("tailscale")),
        "tailscale_ip": ts_ip,
        "tailscale_url": tailscale_url,
        "remote_ready": bool(tailscale_url),
        "custom_remote_url": custom_url,
        "port": port,
        "updated_at": int(saved.get("updated_at") or 0),
        "setup_steps": [
            "1. Install & sign into Tailscale on your home PC/iMac and on your Android phone (same Tailscale account).",
            "2. Keep Tailscale Always-On VPN enabled on Android so mobile data (5G/LTE) routes privately to your home mesh.",
            "3. Scan the QR code on /pair-qr (or Thor :8428/pair) once — Gemma Studio automatically saves both your home LAN IP and your 100.x Tailscale remote URL.",
        ],
    }


def save_remote_access_config(
    tailscale_ip: str = "",
    custom_remote_url: str = "",
    port: int = 8420,
) -> dict[str, Any]:
    cur = get_remote_access_config(port)
    data = {
        "tailscale_ip": (tailscale_ip or cur.get("tailscale_ip") or "").strip(),
        "custom_remote_url": (custom_remote_url or "").strip(),
        "port": int(port or 8420),
        "updated_at": int(time.time()),
    }
    REMOTE_CFG_PATH.parent.mkdir(parents=True, exist_ok=True)
    REMOTE_CFG_PATH.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return get_remote_access_config(port)
