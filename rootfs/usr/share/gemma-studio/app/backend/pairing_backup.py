"""Gemma Suite v10.8.0 — Universal QR Pairing, Encrypted Recovery Kit, 6-Digit PIN Lock & Auto-Backup."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import shutil
import socket
import threading
import time
from pathlib import Path
from typing import Any

DATA_DIR = Path.home() / ".gemma_studio"
BACKUP_DIR = DATA_DIR / "backups"
LOCK_FILE = DATA_DIR / "local_lock.json"
AUTO_BACKUP_CFG = DATA_DIR / "auto_backup.json"

_PAIR_LOCK = threading.Lock()
_PAIR_CODES: dict[str, dict[str, Any]] = {}  # code -> {expires_at, token, used}
_PAIR_TTL_SEC = 600  # 10 minutes
_MAX_AUTO_BACKUPS = 3


def _ensure_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)


def _detect_local_ips() -> dict[str, str]:
    lan_ip = "127.0.0.1"
    ts_ip = ""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        lan_ip = s.getsockname()[0]
        s.close()
    except Exception:
        pass
    try:
        import subprocess
        r = subprocess.run(["tailscale", "ip", "-4"], capture_output=True, text=True, timeout=1.5)
        if r.returncode == 0:
            for line in (r.stdout or "").splitlines():
                cand = line.strip()
                if cand.startswith("100."):
                    ts_ip = cand
                    break
    except Exception:
        pass
    if not ts_ip:
        try:
            for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
                ip = info[4][0]
                if ip.startswith("100.") and not ts_ip:
                    ts_ip = ip
        except Exception:
            pass
    return {"lan_ip": lan_ip, "tailscale_ip": ts_ip}


def _generate_recovery_code() -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    parts = ["".join(secrets.choice(alphabet) for _ in range(4)) for _ in range(4)]
    return "-".join(parts)


# ---- Pure-stdlib lightweight matrix QR SVG fallback (uses qrcode pkg if installed) ----

def make_qr_svg(payload: str) -> str:
    """Return a real, camera-scannable ISO/IEC 18004 SVG QR code using built-in qr_svg.py."""
    try:
        from .qr_svg import generate_qr_svg
        return generate_qr_svg(payload, module_px=6, quiet=4)
    except Exception:
        import qrcode  # type: ignore
        import qrcode.image.svg  # type: ignore
        import io
        img = qrcode.make(payload, image_factory=qrcode.image.svg.SvgPathImage, box_size=8, border=2)
        buf = io.BytesIO()
        img.save(buf)
        return buf.getvalue().decode("utf-8", errors="ignore")


# ---- 1. Single Universal QR Card ("Pair Any Device") ----

def issue_universal_pair_bundle(port: int = 8420, mesh_port: int = 8421) -> dict[str, Any]:
    ips = _detect_local_ips()
    lan_url = f"http://{ips['lan_ip']}:{port}"
    ts_url = f"http://{ips['tailscale_ip']}:{port}" if ips["tailscale_ip"] else ""
    code = f"{secrets.randbelow(900000) + 100000}"
    token = secrets.token_urlsafe(24)
    expires_at = int(time.time()) + _PAIR_TTL_SEC
    with _PAIR_LOCK:
        # Prune expired codes
        now = time.time()
        for k in [k for k, v in _PAIR_CODES.items() if v["expires_at"] < now]:
            _PAIR_CODES.pop(k, None)
        _PAIR_CODES[code] = {"expires_at": expires_at, "token": token, "used": False}
    apk_payload = json.dumps({
        "type": "gemma_pair",
        "version": "10.9.0",
        "host_url": ts_url or lan_url,
        "lan_url": lan_url,
        "tailscale_url": ts_url,
        "mesh_port": mesh_port,
        "code": code,
        "token": token,
        "expires_at": expires_at,
    })
    return {
        "ok": True,
        "code": code,
        "expires_in_sec": _PAIR_TTL_SEC,
        "expires_at": expires_at,
        "lan_url": lan_url,
        "tailscale_url": ts_url,
        "thin_client_qr_svg": make_qr_svg(lan_url),
        "tailscale_qr_svg": make_qr_svg(ts_url) if ts_url else "",
        "apk_mesh_qr_svg": make_qr_svg(apk_payload),
        "apk_payload": json.loads(apk_payload),
    }


def redeem_pair_code(code: str) -> dict[str, Any]:
    c = (code or "").strip()
    now = time.time()
    with _PAIR_LOCK:
        rec = _PAIR_CODES.get(c)
        if not rec:
            return {"ok": False, "error": "Invalid pairing code."}
        if rec["used"]:
            return {"ok": False, "error": "Pairing code already used."}
        if rec["expires_at"] < now:
            _PAIR_CODES.pop(c, None)
            return {"ok": False, "error": "Pairing code expired. Generate a new code."}
        rec["used"] = True
        return {"ok": True, "token": rec["token"], "device_paired": True}


# ---- 2. One-File Encrypted Backup & Restore ("Gemma Recovery Kit") ----

def _keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hmac.new(key, nonce + counter.to_bytes(4, "big"), hashlib.sha256).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


def encrypt_backup_blob(payload_dict: dict[str, Any], secret: str) -> str:
    """Encrypt JSON dict with PBKDF2-HMAC-SHA256 + HMAC-SHA256 authenticated keystream."""
    if not secret or len(secret) < 6:
        raise ValueError("Passphrase/recovery code must be at least 6 characters.")
    raw = json.dumps(payload_dict, separators=(",", ":")).encode("utf-8")
    salt = secrets.token_bytes(16)
    nonce = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", secret.encode("utf-8"), salt, 200_000, dklen=64)
    enc_key, mac_key = dk[:32], dk[32:]
    ks = _keystream(enc_key, nonce, len(raw))
    ct = bytes(a ^ b for a, b in zip(raw, ks))
    tag = hmac.new(mac_key, salt + nonce + ct, hashlib.sha256).digest()
    env = {
        "format": "gemma-recovery-kit-v1",
        "version": "10.9.0",
        "created_at": int(time.time()),
        "salt": base64.b64encode(salt).decode("ascii"),
        "nonce": base64.b64encode(nonce).decode("ascii"),
        "tag": base64.b64encode(tag).decode("ascii"),
        "ct": base64.b64encode(ct).decode("ascii"),
    }
    return json.dumps(env, indent=2)


def decrypt_backup_blob(blob_text: str, secret: str) -> dict[str, Any]:
    env = json.loads(blob_text)
    if env.get("format") != "gemma-recovery-kit-v1":
        raise ValueError("Unsupported backup format.")
    salt = base64.b64decode(env["salt"])
    nonce = base64.b64decode(env["nonce"])
    tag = base64.b64decode(env["tag"])
    ct = base64.b64decode(env["ct"])
    dk = hashlib.pbkdf2_hmac("sha256", secret.encode("utf-8"), salt, 200_000, dklen=64)
    enc_key, mac_key = dk[:32], dk[32:]
    expected = hmac.new(mac_key, salt + nonce + ct, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected):
        raise ValueError("Wrong passphrase/recovery code or corrupted backup file.")
    ks = _keystream(enc_key, nonce, len(ct))
    raw = bytes(a ^ b for a, b in zip(ct, ks))
    return json.loads(raw.decode("utf-8"))


def collect_backup_payload() -> dict[str, Any]:
    """Gather benign settings, memories, lock metadata, and auto-backup config."""
    _ensure_dirs()
    files: dict[str, Any] = {}
    for p in DATA_DIR.glob("*.json"):
        if p.name in ("local_lock.json",):
            continue
        try:
            files[p.name] = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "suite_version": "10.9.0",
        "exported_at": int(time.time()),
        "files": files,
    }


def export_recovery_kit(passphrase: str = "") -> dict[str, Any]:
    _ensure_dirs()
    rec_code = passphrase.strip() or _generate_recovery_code()
    payload = collect_backup_payload()
    blob = encrypt_backup_blob(payload, rec_code)
    fname = f"gemma-recovery-{time.strftime('%Y%m%d-%H%M%S')}.gemma-backup"
    out_p = BACKUP_DIR / fname
    out_p.write_text(blob, encoding="utf-8")
    _prune_auto_backups()
    return {
        "ok": True,
        "filename": fname,
        "path": str(out_p),
        "recovery_code": rec_code,
        "recovery_qr_svg": make_qr_svg(f"gemma-recovery://{rec_code}"),
        "size_bytes": len(blob.encode("utf-8")),
        "backup_blob": blob,
    }


def restore_recovery_kit(blob_text: str, passphrase: str) -> dict[str, Any]:
    _ensure_dirs()
    data = decrypt_backup_blob(blob_text, passphrase.strip())
    restored = []
    for name, content in (data.get("files") or {}).items():
        if "/" in name or ".." in name or not name.endswith(".json"):
            continue
        (DATA_DIR / name).write_text(json.dumps(content, indent=2), encoding="utf-8")
        restored.append(name)
    return {"ok": True, "suite_version": data.get("suite_version"), "restored_files": restored}


# ---- 3. 6-Digit PIN / Passkey Local Lock ----

def _hash_pin(pin: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt, 150_000).hex()


def get_lock_status() -> dict[str, Any]:
    _ensure_dirs()
    if not LOCK_FILE.is_file():
        return {"enabled": False, "pin_set": False}
    try:
        d = json.loads(LOCK_FILE.read_text(encoding="utf-8"))
        return {"enabled": bool(d.get("enabled")), "pin_set": bool(d.get("pin_hash"))}
    except Exception:
        return {"enabled": False, "pin_set": False}


def set_local_pin(pin: str) -> dict[str, Any]:
    _ensure_dirs()
    p = (pin or "").strip()
    if not (len(p) == 6 and p.isdigit()):
        return {"ok": False, "error": "PIN must be exactly 6 digits."}
    salt = secrets.token_bytes(16)
    LOCK_FILE.write_text(json.dumps({
        "enabled": True,
        "salt": base64.b64encode(salt).decode("ascii"),
        "pin_hash": _hash_pin(p, salt),
        "updated_at": int(time.time()),
    }, indent=2), encoding="utf-8")
    return {"ok": True, "enabled": True}


def verify_local_pin(pin: str) -> dict[str, Any]:
    if not LOCK_FILE.is_file():
        return {"ok": True, "unlocked": True, "token": ""}
    d = json.loads(LOCK_FILE.read_text(encoding="utf-8"))
    if not d.get("enabled"):
        return {"ok": True, "unlocked": True, "token": ""}
    salt = base64.b64decode(d["salt"])
    ok = hmac.compare_digest(_hash_pin((pin or "").strip(), salt), d.get("pin_hash", ""))
    if not ok:
        return {"ok": False, "unlocked": False, "error": "Incorrect 6-digit PIN."}
    return {"ok": True, "unlocked": True, "token": secrets.token_urlsafe(24), "trusted_days": 30}


def disable_local_pin(current_pin: str) -> dict[str, Any]:
    chk = verify_local_pin(current_pin)
    if not chk.get("ok"):
        return chk
    if LOCK_FILE.is_file():
        LOCK_FILE.unlink()
    return {"ok": True, "enabled": False}


# ---- 4. Auto-Backup Toggle (weekly snapshots, keeps last 3) ----

def _prune_auto_backups() -> None:
    files = sorted(BACKUP_DIR.glob("gemma-auto-*.gemma-backup"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old in files[_MAX_AUTO_BACKUPS:]:
        try:
            old.unlink()
        except Exception:
            pass


def get_auto_backup_config() -> dict[str, Any]:
    _ensure_dirs()
    defaults = {"enabled": False, "interval_days": 7, "keep_last": _MAX_AUTO_BACKUPS, "last_run": 0, "backup_dir": str(BACKUP_DIR)}
    if AUTO_BACKUP_CFG.is_file():
        try:
            defaults.update(json.loads(AUTO_BACKUP_CFG.read_text(encoding="utf-8")))
        except Exception:
            pass
    defaults["existing_snapshots"] = sorted([p.name for p in BACKUP_DIR.glob("*.gemma-backup")], reverse=True)[:10]
    return defaults


def set_auto_backup_config(enabled: bool, interval_days: int = 7) -> dict[str, Any]:
    _ensure_dirs()
    cur = get_auto_backup_config()
    cur["enabled"] = bool(enabled)
    cur["interval_days"] = max(1, min(int(interval_days or 7), 30))
    cur.pop("existing_snapshots", None)
    AUTO_BACKUP_CFG.write_text(json.dumps(cur, indent=2), encoding="utf-8")
    return get_auto_backup_config()


def run_auto_backup_now() -> dict[str, Any]:
    _ensure_dirs()
    rec_code = _generate_recovery_code()
    payload = collect_backup_payload()
    blob = encrypt_backup_blob(payload, rec_code)
    fname = f"gemma-auto-{time.strftime('%Y%m%d-%H%M%S')}.gemma-backup"
    out_p = BACKUP_DIR / fname
    out_p.write_text(blob, encoding="utf-8")
    _prune_auto_backups()
    cfg = get_auto_backup_config()
    cfg["last_run"] = int(time.time())
    cfg.pop("existing_snapshots", None)
    AUTO_BACKUP_CFG.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return {"ok": True, "filename": fname, "recovery_code": rec_code, "path": str(out_p)}
