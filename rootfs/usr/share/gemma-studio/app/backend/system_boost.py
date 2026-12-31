"""4-Level Reversible System Turbo Boost Manager for Fedora GNOME.

Levels (auto-restored to 0 the instant Gemma Studio closes):
  0 = Off      : Normal desktop, nothing touched.
  1 = Light    : Disables GNOME UI animations only. SyncThing, Tailscale & all services stay 100% running.
  2 = Balanced : Level 1 + Performance power profile + pauses GNOME file indexers (Tracker/LocalSearch/Evolution).
                 SyncThing & Tailscale STILL stay 100% running.
  3 = Maximum  : Level 2 + temporarily pauses SyncThing while Gemma Studio is open.
                 Tailscale, SSH, Wi-Fi, PipeWire, mbpfan & creative/CAD apps are NEVER touched at any level.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
import shutil
import subprocess
from datetime import datetime, timezone
from typing import Any

from .db import DATA_DIR

SNAPSHOT_PATH = DATA_DIR / "boost_snapshot.json"
PREFS_PATH = DATA_DIR / "boost_prefs.json"

INDEXER_SERVICES = [
    "localsearch-3.service",
    "tracker-miner-fs-3.service",
    "tracker-miner-rss-3.service",
    "tracker-extract-3.service",
    "evolution-addressbook-factory.service",
    "evolution-calendar-factory.service",
    "evolution-source-registry.service",
]

LEVEL_META = {
    0: {"name": "Off", "desc": "Normal desktop — nothing changed."},
    1: {"name": "Light", "desc": "GNOME UI animations OFF · SyncThing, Tailscale & all background apps stay ON."},
    2: {"name": "Balanced", "desc": "Animations OFF + Performance power + pauses GNOME indexers · SyncThing & Tailscale stay ON."},
    3: {"name": "Maximum", "desc": "All of Balanced + temporarily pauses SyncThing while open (Tailscale/SSH/fans stay ON)."},
}


def _run_cmd(cmd: list[str], timeout: float = 4.0) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout or "").strip()
    except Exception:
        return 1, ""


def get_boost_prefs() -> dict[str, Any]:
    # Default to Level 1 (Light: UI animations only, SyncThing stays running!)
    defaults: dict[str, Any] = {"default_level": 1, "auto_boost_on_launch": True}
    if PREFS_PATH.exists():
        try:
            saved = json.loads(PREFS_PATH.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                if "default_level" in saved:
                    defaults["default_level"] = max(0, min(3, int(saved["default_level"])))
                if "auto_boost_on_launch" in saved:
                    defaults["auto_boost_on_launch"] = bool(saved["auto_boost_on_launch"])
        except Exception:
            pass
    return defaults


def save_boost_prefs(updates: dict[str, Any]) -> dict[str, Any]:
    prefs = get_boost_prefs()
    if "default_level" in updates and updates["default_level"] is not None:
        prefs["default_level"] = max(0, min(3, int(updates["default_level"])))
    if "auto_boost_on_launch" in updates and updates["auto_boost_on_launch"] is not None:
        prefs["auto_boost_on_launch"] = bool(updates["auto_boost_on_launch"])
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    PREFS_PATH.write_text(json.dumps(prefs, indent=2), encoding="utf-8")
    return prefs


def _load_snapshot() -> dict[str, Any] | None:
    if not SNAPSHOT_PATH.exists():
        return None
    try:
        return json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    except Exception:
        return None


def _save_snapshot(snap: dict[str, Any]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SNAPSHOT_PATH.write_text(json.dumps(snap, indent=2), encoding="utf-8")


def get_boost_status() -> dict[str, Any]:
    snap = _load_snapshot()
    prefs = get_boost_prefs()
    level = int(snap.get("level", 0)) if snap else 0
    meta = LEVEL_META.get(level, LEVEL_META[0])
    return {
        "active": level > 0,
        "level": level,
        "level_name": meta["name"],
        "level_desc": meta["desc"],
        "levels": LEVEL_META,
        "prefs": prefs,
        "snapshot": snap,
        "summary": f"Boost L{level} ({meta['name']}): {meta['desc']}" if level > 0 else "Boost Off (Normal Desktop)",
    }



def _boost_ollama_priority(enable: bool) -> bool:
    """Best-effort CPU/IO priority boost for ollama processes (never prompts for sudo; restores cleanly)."""
    if not shutil.which("pgrep"):
        return False
    rc, out = _run_cmd(["pgrep", "-x", "ollama"])
    if rc != 0 or not out:
        return False
    pids = [p.strip() for p in out.splitlines() if p.strip().isdigit()]
    changed = False
    for pid in pids:
        if shutil.which("ionice"):
            r1, _ = _run_cmd(["ionice", "-c", "2", "-n", "0" if enable else "4", "-p", pid])
            changed = changed or (r1 == 0)
        if shutil.which("renice"):
            r2, _ = _run_cmd(["renice", "-n", "-5" if enable else "0", "-p", pid])
            changed = changed or (r2 == 0)
    return changed


def _ensure_snapshot() -> dict[str, Any]:
    snap = _load_snapshot()
    if snap:
        return snap
    return {
        "engaged_at": datetime.now(timezone.utc).isoformat(),
        "level": 0,
        "prev_animations": None,
        "animations_changed": False,
        "paused_services": [],
        "prev_power_profile": None,
        "applied_power_profile": None,
        "priority_boosted": False,
    }


def set_boost_level(target_level: int, *, persist_default: bool = False) -> dict[str, Any]:
    """Smoothly transition live Fedora Turbo Boost to level 0, 1, 2, or 3 (only changing the delta)."""
    lvl = max(0, min(3, int(target_level)))
    if persist_default:
        save_boost_prefs({"default_level": lvl})
    if lvl == 0:
        return restore_boost()

    snap = _ensure_snapshot()
    paused: list[str] = list(snap.get("paused_services") or [])

    # Level >= 1: GNOME UI Animations OFF
    if shutil.which("gsettings") and not snap.get("animations_changed"):
        rc, cur = _run_cmd(["gsettings", "get", "org.gnome.desktop.interface", "enable-animations"])
        if rc == 0 and cur in ("true", "false"):
            snap["prev_animations"] = cur
            if cur == "true":
                rc2, _ = _run_cmd(["gsettings", "set", "org.gnome.desktop.interface", "enable-animations", "false"])
                if rc2 == 0:
                    snap["animations_changed"] = True

    # Level >= 2: Performance power profile + pause GNOME file indexers + ollama IO/CPU priority (SyncThing stays ON!)
    if lvl >= 2:
        if not snap.get("priority_boosted"):
            snap["priority_boosted"] = _boost_ollama_priority(True)
        if shutil.which("powerprofilesctl") and not snap.get("applied_power_profile"):
            rc, cur_prof = _run_cmd(["powerprofilesctl", "get"])
            if rc == 0 and cur_prof:
                snap["prev_power_profile"] = cur_prof
                if cur_prof != "performance":
                    rc_set, _ = _run_cmd(["powerprofilesctl", "set", "performance"])
                    if rc_set == 0:
                        snap["applied_power_profile"] = "performance"
        if shutil.which("systemctl"):
            for svc in INDEXER_SERVICES:
                if svc in paused:
                    continue
                rc, st = _run_cmd(["systemctl", "--user", "is-active", svc])
                if rc == 0 and st == "active":
                    rc_stop, _ = _run_cmd(["systemctl", "--user", "stop", svc], timeout=5.0)
                    if rc_stop == 0:
                        paused.append(svc)
    else:
        # Stepping down from 2/3 -> 1: restore power profile, priority & indexers immediately
        if snap.get("priority_boosted"):
            _boost_ollama_priority(False)
            snap["priority_boosted"] = False
        if snap.get("applied_power_profile") and snap.get("prev_power_profile") and shutil.which("powerprofilesctl"):
            _run_cmd(["powerprofilesctl", "set", snap["prev_power_profile"]])
            snap["applied_power_profile"] = None
        if shutil.which("systemctl"):
            for svc in list(paused):
                if svc in INDEXER_SERVICES:
                    _run_cmd(["systemctl", "--user", "start", svc], timeout=5.0)
                    paused.remove(svc)

    # Level == 3: Also pause SyncThing (and immediately restart it if stepping down to <= 2!)
    if lvl >= 3:
        if "syncthing.service" not in paused and shutil.which("systemctl"):
            rc, st = _run_cmd(["systemctl", "--user", "is-active", "syncthing.service"])
            if rc == 0 and st == "active":
                rc_stop, _ = _run_cmd(["systemctl", "--user", "stop", "syncthing.service"], timeout=5.0)
                if rc_stop == 0:
                    paused.append("syncthing.service")
    else:
        if "syncthing.service" in paused and shutil.which("systemctl"):
            _run_cmd(["systemctl", "--user", "start", "syncthing.service"], timeout=5.0)
            paused.remove("syncthing.service")

    snap["paused_services"] = paused
    snap["level"] = lvl
    _save_snapshot(snap)
    return get_boost_status()


def engage_boost(*, force: bool = False, level: int | None = None) -> dict[str, Any]:
    prefs = get_boost_prefs()
    if not force and not prefs.get("auto_boost_on_launch", True):
        return get_boost_status()
    target = prefs.get("default_level", 1) if level is None else int(level)
    return set_boost_level(target, persist_default=False)


def restore_boost() -> dict[str, Any]:
    """Restore every snapshotted Fedora setting and restart any paused services."""
    snap = _load_snapshot()
    if not snap:
        return get_boost_status()

    if snap.get("animations_changed") and snap.get("prev_animations") in ("true", "false") and shutil.which("gsettings"):
        _run_cmd(["gsettings", "set", "org.gnome.desktop.interface", "enable-animations", snap["prev_animations"]])

    if shutil.which("systemctl"):
        for svc in snap.get("paused_services") or []:
            _run_cmd(["systemctl", "--user", "start", svc], timeout=5.0)

    if snap.get("priority_boosted"):
        _boost_ollama_priority(False)

    if snap.get("prev_power_profile") and snap.get("applied_power_profile") and shutil.which("powerprofilesctl"):
        _run_cmd(["powerprofilesctl", "set", snap["prev_power_profile"]])

    try:
        SNAPSHOT_PATH.unlink(missing_ok=True)
    except Exception:
        pass
    return get_boost_status()


def recover_if_stale() -> None:
    if SNAPSHOT_PATH.exists():
        rc, out = _run_cmd(["pgrep", "-f", "class=GemmaStudio"])
        if rc != 0 or not out:
            restore_boost()


# ---- v4.2 Temporary Linux ZRAM Swap Safety Net & Tailscale Remote Access ----

ZRAM_SNAPSHOT_PATH = DATA_DIR / "zram_snapshot.json"
SYSTEMD_SERVICE_PATH = Path.home() / ".config" / "systemd" / "user" / "gemma-studio.service"


def get_zram_status() -> dict[str, Any]:
    """Read current Linux /dev/zram0 swap size directly from sysfs (zero overhead)."""
    disksize_p = Path("/sys/block/zram0/disksize")
    size_bytes = 0
    if disksize_p.exists():
        try:
            size_bytes = int(disksize_p.read_text(encoding="utf-8").strip())
        except Exception:
            size_bytes = 0
    active_swap = False
    try:
        swaps = Path("/proc/swaps").read_text(encoding="utf-8", errors="ignore")
        active_swap = "/dev/zram0" in swaps
    except Exception:
        pass
    size_gb = round(size_bytes / (1024 ** 3), 1) if size_bytes else 0.0
    snap = None
    if ZRAM_SNAPSHOT_PATH.exists():
        try:
            snap = json.loads(ZRAM_SNAPSHOT_PATH.read_text(encoding="utf-8"))
        except Exception:
            snap = None
    return {
        "available": disksize_p.exists() or bool(shutil.which("zramctl")),
        "active_swap": active_swap,
        "size_gb": size_gb,
        "safety_net_enabled": bool(snap and snap.get("enabled")) or (active_swap and size_gb >= 7.5),
        "original_size_gb": snap.get("original_size_gb") if snap else size_gb,
    }


def set_zram_safety_net(enable: bool, size_gb: int = 8) -> dict[str, Any]:
    """Temporarily resize /dev/zram0 to size_gb (default 8 GB) via pkexec, or restore original size.
    Never modifies /etc/systemd/zram-generator.conf so a reboot also cleanly reverts."""
    cur = get_zram_status()
    target_gb = max(2, min(16, int(size_gb)))
    if not enable:
        target_gb = max(2, int(round(cur.get("original_size_gb") or 4)))

    if enable and not ZRAM_SNAPSHOT_PATH.exists():
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        ZRAM_SNAPSHOT_PATH.write_text(
            json.dumps({"enabled": True, "original_size_gb": cur.get("size_gb") or 4.0}, indent=2),
            encoding="utf-8",
        )

    shell_cmd = (
        f"swapoff /dev/zram0 2>/dev/null || true; "
        f"zramctl --reset /dev/zram0 2>/dev/null || true; "
        f"zramctl /dev/zram0 --size {target_gb}G --algorithm zstd && "
        f"mkswap -L zram0 /dev/zram0 && swapon -p 100 /dev/zram0"
    )
    runner = ["pkexec", "bash", "-c", shell_cmd] if shutil.which("pkexec") else ["bash", "-c", shell_cmd]
    rc, out = _run_cmd(runner, timeout=30.0)
    if rc != 0:
        return {
            **get_zram_status(),
            "ok": False,
            "error": "Could not resize zram0 (authorization canceled or zramctl unavailable).",
            "manual_cmd": f"sudo bash -c '{shell_cmd}'",
        }
    if not enable:
        ZRAM_SNAPSHOT_PATH.unlink(missing_ok=True)
    return {**get_zram_status(), "ok": True, "output": out}


def get_tailscale_access_status() -> dict[str, Any]:
    """Check Tailscale IPv4 and whether Gemma Studio is configured for Tailscale mesh remote access."""
    ts_ip = ""
    if shutil.which("tailscale"):
        rc, out = _run_cmd(["tailscale", "ip", "-4"], timeout=3.0)
        if rc == 0 and out:
            ts_ip = out.splitlines()[0].strip()
    port = os.environ.get("GEMMA_STUDIO_PORT", "8420")
    bound_remote = False
    if SYSTEMD_SERVICE_PATH.exists():
        try:
            svc_txt = SYSTEMD_SERVICE_PATH.read_text(encoding="utf-8")
            bound_remote = "GEMMA_STUDIO_HOST=0.0.0.0" in svc_txt or (bool(ts_ip) and f"GEMMA_STUDIO_HOST={ts_ip}" in svc_txt)
        except Exception:
            pass
    remote_url = f"http://{ts_ip}:{port}" if ts_ip else f"http://<your-tailscale-ip>:{port}"
    return {
        "tailscale_installed": bool(shutil.which("tailscale")),
        "tailscale_ip": ts_ip,
        "enabled": bound_remote,
        "remote_url": remote_url,
        "firewall_cmd": "sudo firewall-cmd --zone=trusted --add-interface=tailscale0 --permanent && sudo firewall-cmd --reload",
    }


def set_tailscale_remote_access(enable: bool) -> dict[str, Any]:
    """Toggle Gemma Studio systemd service bind between 0.0.0.0 (Local + Tailscale) and 127.0.0.1 (Local Only)."""
    target_host = "0.0.0.0" if enable else "127.0.0.1"
    updated = False
    if SYSTEMD_SERVICE_PATH.exists():
        txt = SYSTEMD_SERVICE_PATH.read_text(encoding="utf-8")
        new_txt = re.sub(r"Environment=GEMMA_STUDIO_HOST=\S+", f"Environment=GEMMA_STUDIO_HOST={target_host}", txt)
        if new_txt != txt:
            SYSTEMD_SERVICE_PATH.write_text(new_txt, encoding="utf-8")
            updated = True
        if shutil.which("systemctl"):
            _run_cmd(["systemctl", "--user", "daemon-reload"], timeout=5.0)
    status = get_tailscale_access_status()
    return {
        **status,
        "ok": True,
        "updated": updated,
        "restart_needed": updated,
        "message": (
            f"Tailscale Remote Access enabled! Restart Gemma Studio, then open {status['remote_url']} on your phone or handheld."
            if enable
            else "Switched back to Local-Only mode (127.0.0.1). Restart Gemma Studio to apply."
        ),
    }
