"""Gemma Studio v10.5.2 — Universal Cross-OS Connection Doctor.

Audits every connection and failure point across Linux (Fedora / SteamOS /
Bazzite / Debian / Ubuntu), Windows, macOS, and Android/Termux:
  1. Ollama binary discovery (PATH + well-known OS install paths) & live ping
  2. Ollama Keep-Alive Watchdog health (thread alive, restarts, owned flag)
  3. Cross-OS Ventoy USB mount detection (/run/media, /media, /mnt, /Volumes, D:-Z:)
  4. Local port readiness (:8420 Studio, :11434 Ollama, :8790 LAN Node Agent)
  5. Account & Profile Sync vault/folder writability & cipher status
  6. RPC Pool binary availability & OS/arch profile
  7. Cloud Gemini API key & local OAuth cert presence (no secrets leaked)
  8. Offline-safe LAN IP discovery (UDP probe -> getaddrinfo -> 127.0.0.1)
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import socket
import string
import urllib.request
from pathlib import Path
from typing import Any

STUDIO_HOME = Path.home() / ".gemma-studio"


def detect_lan_ip() -> str:
    """Offline-safe cross-OS LAN IP detection."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(0.5)
            s.connect(("8.8.8.8", 80))
            ip = str(s.getsockname()[0])
            if ip and not ip.startswith("127."):
                return ip
    except Exception:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = str(info[4][0])
            if ip and not ip.startswith("127."):
                return ip
    except Exception:
        pass
    return "127.0.0.1"


def find_ollama_binary() -> str:
    """Locate Ollama across Linux, macOS, Windows, and Termux."""
    found = shutil.which("ollama")
    if found:
        return found
    sys_name = platform.system().lower()
    candidates: list[Path] = []
    if sys_name.startswith("win"):
        local_app = os.environ.get("LOCALAPPDATA", "")
        if local_app:
            candidates.append(Path(local_app) / "Programs" / "Ollama" / "ollama.exe")
        candidates.append(Path(r"C:\Program Files\Ollama\ollama.exe"))
    elif sys_name == "darwin":
        candidates.extend([
            Path("/Applications/Ollama.app/Contents/Resources/ollama"),
            Path("/opt/homebrew/bin/ollama"),
            Path("/usr/local/bin/ollama"),
        ])
    else:
        candidates.extend([
            Path("/usr/local/bin/ollama"),
            Path("/usr/bin/ollama"),
            Path.home() / ".local" / "bin" / "ollama",
            Path("/data/data/com.termux/files/usr/bin/ollama"),
        ])
    for c in candidates:
        if c.is_file():
            return str(c)
    return ""


def detect_ventoy_mounts() -> list[str]:
    """Cross-OS Ventoy / Gemma_Models USB mount detector."""
    found: list[str] = []
    sys_name = platform.system().lower()
    roots: list[Path] = []

    if sys_name.startswith("win"):
        for letter in string.ascii_uppercase[3:]:  # D: through Z:
            roots.append(Path(f"{letter}:\\"))
    elif sys_name == "darwin":
        vol = Path("/Volumes")
        if vol.is_dir():
            try:
                roots.extend(p for p in vol.iterdir() if p.is_dir())
            except Exception:
                pass
    else:
        for base in (Path("/run/media"), Path("/media"), Path("/mnt")):
            if not base.is_dir():
                continue
            try:
                for p in base.iterdir():
                    if not p.is_dir():
                        continue
                    roots.append(p)
                    # Handle /run/media/<user>/<label>
                    try:
                        for sub in p.iterdir():
                            if sub.is_dir():
                                roots.append(sub)
                    except Exception:
                        pass
            except Exception:
                pass

    for r in roots:
        try:
            name_low = r.name.lower()
            if (
                "ventoy" in name_low
                or (r / "Gemma_Models").is_dir()
                or (r / "Gemma_Bench").is_dir()
                or (r / "ventoy").is_dir()
            ):
                s = str(r)
                if s not in found:
                    found.append(s)
        except Exception:
            pass
    return found


def check_tcp_port(host: str, port: int, timeout: float = 0.6) -> bool:
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except Exception:
        return False


def _ping_http(url: str, timeout: float = 1.8) -> tuple[bool, int]:
    req = urllib.request.Request(url, headers={"User-Agent": "Gemma-Studio-Doctor/10.5.2"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status == 200, int(resp.status)
    except Exception:
        return False, 0


def run_connection_doctor(
    ollama_url: str = "http://127.0.0.1:11434",
    watchdog_status: dict[str, Any] | None = None,
    account_status: dict[str, Any] | None = None,
    rpc_status: dict[str, Any] | None = None,
    has_gemini_key: bool = False,
) -> dict[str, Any]:
    """Return a structured cross-OS health matrix with actionable remediation hints."""
    checks: list[dict[str, Any]] = []
    sys_name = platform.system().lower()
    os_label = f"{platform.system()} {platform.release()} ({platform.machine()})"

    # 1. Ollama Engine & Binary
    ol_bin = find_ollama_binary()
    ol_ok, _ = _ping_http(f"{ollama_url.rstrip('/')}/api/tags")
    if ol_ok:
        checks.append({
            "id": "ollama",
            "label": "Ollama Engine",
            "status": "ok",
            "detail": f"Online at {ollama_url}",
            "hint": "",
        })
    elif ol_bin:
        checks.append({
            "id": "ollama",
            "label": "Ollama Engine",
            "status": "warn",
            "detail": f"Installed ({ol_bin}) but not responding at {ollama_url}",
            "hint": "Click Restart Now or check Setup Wizard Step 2.",
        })
    else:
        cmd_hint = (
            "winget install Ollama.Ollama" if sys_name.startswith("win")
            else "brew install ollama" if sys_name == "darwin"
            else "curl -fsSL https://ollama.com/install.sh | sh"
        )
        checks.append({
            "id": "ollama",
            "label": "Ollama Engine",
            "status": "fail",
            "detail": "Not installed in PATH or standard OS locations",
            "hint": f"Install with: {cmd_hint} (or point to a remote LAN Ollama URL).",
        })

    # 2. Ollama Keep-Alive Watchdog
    wd = watchdog_status or {}
    if wd:
        wd_ok = bool(wd.get("thread_alive")) and bool(wd.get("enabled", True))
        restarts = int(wd.get("restart_count") or 0)
        checks.append({
            "id": "ollama_watchdog",
            "label": "Ollama Keep-Alive Watchdog",
            "status": "ok" if wd_ok else "warn",
            "detail": f"{'Active' if wd_ok else 'Paused'} · auto-restarts: {restarts}",
            "hint": "" if wd_ok else "Enable Keep-Alive to auto-restart Ollama after sleep or crashes.",
        })

    # 3. Local Ports
    p8420 = check_tcp_port("127.0.0.1", 8420)
    p8790 = check_tcp_port("127.0.0.1", 8790)
    checks.append({
        "id": "ports",
        "label": "Local Service Ports",
        "status": "ok" if p8420 else "warn",
        "detail": f":8420 Studio {'OPEN' if p8420 else 'closed'} · :8790 Node Agent {'OPEN' if p8790 else 'off'}",
        "hint": "" if p8790 else "Node Agent (:8790) is optional—enable only when pairing this device as a LAN worker.",
    })

    # 4. Cross-OS Ventoy USB Mounts
    mounts = detect_ventoy_mounts()
    checks.append({
        "id": "ventoy_usb",
        "label": "Ventoy / Gemma USB",
        "status": "ok" if mounts else "info",
        "detail": ", ".join(mounts) if mounts else "No Ventoy USB detected on this OS",
        "hint": "" if mounts else "Plug in a Ventoy USB (labeled Ventoy or containing Gemma_Models/), or use local file browsing.",
    })

    # 5. Account & Profile Sync Vault
    acc = account_status or {}
    sync_dir = str(acc.get("sync_folder") or "").strip()
    sync_writable = False
    if sync_dir:
        try:
            sd = Path(sync_dir).expanduser()
            sd.mkdir(parents=True, exist_ok=True)
            sync_writable = os.access(sd, os.W_OK)
        except Exception:
            sync_writable = False
    checks.append({
        "id": "account_sync",
        "label": "Account & Profile Sync",
        "status": "ok" if acc.get("vault_exists") else "info",
        "detail": (
            f"Vault saved ({acc.get('cipher_backend', 'encrypted')})"
            + (f" · Sync folder {'writable' if sync_writable else 'not set/read-only'}" if sync_dir else "")
        ) if acc.get("vault_exists") else "No encrypted profile vault saved on this device yet",
        "hint": "" if acc.get("vault_exists") else "Open Account & Sync to save settings or clone from another device with a 6-digit code.",
    })

    # 6. RPC Pool Binaries
    rpc = rpc_status or {}
    rpc_ok = bool(rpc.get("rpc_server", {}).get("found") and rpc.get("llama_server", {}).get("found"))
    checks.append({
        "id": "rpc_binaries",
        "label": "RPC Pool Binaries",
        "status": "ok" if rpc_ok else "info",
        "detail": f"{'Installed' if rpc_ok else 'Optional / not installed'} ({rpc.get('platform', platform.machine())})",
        "hint": "" if rpc_ok else "Install only if pooling RAM across multiple devices (Setup Wizard Step 5).",
    })

    # 7. Cloud Gemini Key & OAuth Certs
    oauth_found = [
        p.name for p in (
            STUDIO_HOME / "credentials.json",
            STUDIO_HOME / "token.json",
            STUDIO_HOME / "google_oauth_client.json",
            STUDIO_HOME / "google_oauth_token.json",
        ) if p.is_file()
    ]
    checks.append({
        "id": "cloud_auth",
        "label": "Cloud Gemini & OAuth",
        "status": "ok" if has_gemini_key else "info",
        "detail": f"Gemini key: {'configured' if has_gemini_key else 'not set'} · OAuth files: {len(oauth_found)}",
        "hint": "" if has_gemini_key else "Optional — add a Gemini API key for Smart Verify or stay 100% local.",
    })

    ok_count = sum(1 for c in checks if c["status"] == "ok")
    warn_count = sum(1 for c in checks if c["status"] == "warn")
    fail_count = sum(1 for c in checks if c["status"] == "fail")

    return {
        "ok": True,
        "os": os_label,
        "platform": sys_name,
        "lan_ip": detect_lan_ip(),
        "ventoy_mounts": mounts,
        "summary": {"ok": ok_count, "warn": warn_count, "fail": fail_count, "total": len(checks)},
        "checks": checks,
    }
