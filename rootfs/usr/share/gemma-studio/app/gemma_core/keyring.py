"""Gemma Suite v12.3.4 — Delegated Fleet Trust Key & Mobile Pairing Station (HMAC-SHA256)."""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import socket
import time
from pathlib import Path
from typing import Any

KEYRING_PATH = Path.home() / ".config/gemma-suite/mesh-keyring.json"
TOKEN_WINDOW_SEC = 300  # 5-minute rotating walk-up pairing PIN


def _detect_lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def ensure_keyring(
    primary_lan_url: str = "",
    tailscale_url: str = "",
    usb_ncm_url: str = "http://10.88.0.2:8420",
    handheld_fallback_url: str = "",
) -> dict[str, Any]:
    if KEYRING_PATH.is_file():
        try:
            data = json.loads(KEYRING_PATH.read_text(encoding="utf-8"))
            if data.get("fleet_secret"):
                return data
        except Exception:
            pass
    KEYRING_PATH.parent.mkdir(parents=True, exist_ok=True)
    ip = _detect_lan_ip()
    bundle = {
        "schema_version": "2.1",
        "fleet_id": f"gemma-fleet-{secrets.token_hex(4)}",
        "fleet_secret": secrets.token_hex(32),
        "primary_lan_url": primary_lan_url or f"http://{ip}:8420",
        "tailscale_url": tailscale_url,
        "usb_ncm_url": usb_ncm_url,
        "handheld_fallback_url": handheld_fallback_url or usb_ncm_url,
        "issued_at": int(time.time()),
    }
    KEYRING_PATH.write_text(json.dumps(bundle, indent=2), encoding="utf-8")
    return bundle


def import_keyring(bundle: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(bundle, dict) or not bundle.get("fleet_secret") or not bundle.get("primary_lan_url"):
        return {"ok": False, "error": "Invalid fleet keyring bundle (missing fleet_secret or primary_lan_url)."}
    KEYRING_PATH.parent.mkdir(parents=True, exist_ok=True)
    KEYRING_PATH.write_text(json.dumps(bundle, indent=2), encoding="utf-8")
    return {"ok": True, "fleet_id": bundle.get("fleet_id", "gemma-fleet"), "primary_lan_url": bundle["primary_lan_url"]}


def generate_rotating_pin(secret_hex: str, bucket: int | None = None) -> tuple[str, int]:
    now = int(time.time())
    b = bucket if bucket is not None else (now // TOKEN_WINDOW_SEC)
    sig = hmac.new(secret_hex.encode("utf-8"), f"gemma-station:{b}".encode("utf-8"), hashlib.sha256).digest()
    code_int = int.from_bytes(sig[:4], "big") % 1_000_000
    expires_in = TOKEN_WINDOW_SEC - (now % TOKEN_WINDOW_SEC)
    return f"{code_int:06d}", expires_in


def verify_rotating_pin(pin: str, secret_hex: str) -> bool:
    clean = (pin or "").strip()
    if len(clean) != 6 or not clean.isdigit():
        return False
    now_bucket = int(time.time()) // TOKEN_WINDOW_SEC
    for offset in (0, -1):  # Allow 1-window clock grace
        expected, _ = generate_rotating_pin(secret_hex, bucket=now_bucket + offset)
        if hmac.compare_digest(clean, expected):
            return True
    return False


def build_station_payload() -> dict[str, Any]:
    kr = ensure_keyring()
    pin, expires_in = generate_rotating_pin(kr["fleet_secret"])
    payload = {
        "fleet_id": kr["fleet_id"],
        "primary": kr["primary_lan_url"],
        "tailscale": kr.get("tailscale_url", ""),
        "fallback": kr.get("handheld_fallback_url", kr.get("usb_ncm_url", "")),
        "pin": pin,
    }
    return {
        "ok": True,
        "fleet_id": kr["fleet_id"],
        "pin": pin,
        "expires_in_sec": expires_in,
        "primary_lan_url": kr["primary_lan_url"],
        "tailscale_url": kr.get("tailscale_url") or __import__("gemma_core.remote_access", fromlist=["get_remote_access_config"]).get_remote_access_config().get("tailscale_url", ""),
        "handheld_fallback_url": payload["fallback"],
        "qr_payload": json.dumps(payload, separators=(",", ":")),
    }


def redeem_station_pin(pin: str) -> dict[str, Any]:
    kr = ensure_keyring()
    if not verify_rotating_pin(pin, kr["fleet_secret"]):
        return {"ok": False, "error": "Invalid or expired 6-digit pairing PIN."}
    return {
        "ok": True,
        "fleet_id": kr["fleet_id"],
        "primary_lan_url": kr["primary_lan_url"],
        "tailscale_url": kr.get("tailscale_url", ""),
        "usb_ncm_url": kr.get("usb_ncm_url", "http://10.88.0.2:8420"),
        "handheld_fallback_url": kr.get("handheld_fallback_url", ""),
    }
