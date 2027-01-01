"""Gemma Studio — Self-Healing Config & Service Migration Engine.

Runs automatically on backend startup and after every installer/updater run so
settings from older releases never remain hard-locked on a user's machine.
All migrations are idempotent and safe to run repeatedly without wiping user
chats, API keys, or OAuth credentials.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

STUDIO_HOME = Path(os.environ.get("GEMMA_STUDIO_DATA_DIR") or (Path.home() / ".local" / "share" / "gemma-studio"))
STATE_PATH = STUDIO_HOME / "migration_state.json"
SYSTEMD_UNIT = Path.home() / ".config" / "systemd" / "user" / "gemma-studio.service"
CURRENT_SCHEMA_VERSION = 2


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _load_state() -> dict[str, Any]:
    if STATE_PATH.is_file():
        try:
            data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {"schema_version": 0, "applied_migrations": [], "last_run_at": ""}


def _save_state(state: dict[str, Any]) -> None:
    try:
        STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        state["last_run_at"] = _now_iso()
        STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")
    except Exception:
        pass


def _read_systemd_bind_host() -> str:
    if not SYSTEMD_UNIT.is_file():
        return ""
    try:
        txt = SYSTEMD_UNIT.read_text(encoding="utf-8", errors="ignore")
        m = re.search(r"^Environment=GEMMA_STUDIO_HOST=(\S+)", txt, re.MULTILINE)
        return m.group(1).strip() if m else ""
    except Exception:
        return ""


def get_lan_readiness() -> dict[str, Any]:
    """Report whether this device can accept LAN connections on port 8420."""
    env_host = os.environ.get("GEMMA_STUDIO_HOST", "0.0.0.0").strip() or "0.0.0.0"
    svc_host = _read_systemd_bind_host()
    svc_exists = SYSTEMD_UNIT.is_file()
    port = int(os.environ.get("GEMMA_STUDIO_PORT", "8420"))

    runtime_lan_ok = env_host in ("0.0.0.0", "::", "*") or not env_host.startswith("127.")
    svc_lan_ok = (not svc_exists) or (not svc_host) or (svc_host in ("0.0.0.0", "::", "*") or not svc_host.startswith("127."))
    ready = runtime_lan_ok and svc_lan_ok

    reason = ""
    if not runtime_lan_ok:
        reason = f"Running in local-only mode ({env_host}:{port}). Click Enable LAN Sharing to allow other devices to connect."
    elif not svc_lan_ok:
        reason = f"Background service file still specifies {svc_host}. Click Enable LAN Sharing to update it."

    return {
        "ok": True,
        "lan_ready": ready,
        "runtime_host": env_host,
        "service_host": svc_host or "(default)",
        "service_file_exists": svc_exists,
        "port": port,
        "reason": reason,
    }


def _patch_systemd_host_to_lan(restart: bool = False) -> dict[str, Any]:
    """Idempotently rewrite Environment=GEMMA_STUDIO_HOST=127.0.0.1 -> 0.0.0.0."""
    if not SYSTEMD_UNIT.is_file():
        return {"changed": False, "detail": "No systemd user unit found"}
    try:
        orig = SYSTEMD_UNIT.read_text(encoding="utf-8", errors="ignore")
        updated = orig
        if re.search(r"^Environment=GEMMA_STUDIO_HOST=127\.\d+\.\d+\.\d+\s*$", updated, re.MULTILINE):
            updated = re.sub(
                r"^Environment=GEMMA_STUDIO_HOST=127\.\d+\.\d+\.\d+\s*$",
                "Environment=GEMMA_STUDIO_HOST=0.0.0.0",
                updated,
                flags=re.MULTILINE,
            )
        elif "Environment=GEMMA_STUDIO_HOST=" not in updated and "[Service]" in updated:
            updated = updated.replace("[Service]", "[Service]\nEnvironment=GEMMA_STUDIO_HOST=0.0.0.0", 1)

        if updated == orig:
            return {"changed": False, "detail": "Already configured for LAN (0.0.0.0)"}

        SYSTEMD_UNIT.write_text(updated, encoding="utf-8")
        if shutil.which("systemctl"):
            subprocess.run(["systemctl", "--user", "daemon-reload"], check=False, timeout=5)
            if restart:
                subprocess.run(["systemctl", "--user", "restart", "gemma-studio.service"], check=False, timeout=10)
        return {"changed": True, "detail": "Updated gemma-studio.service to GEMMA_STUDIO_HOST=0.0.0.0"}
    except Exception as exc:
        return {"changed": False, "error": str(exc)}


def _migrate_cluster_legacy_ports() -> dict[str, Any]:
    """Fix legacy dead port 8788 references inside saved cluster_config.json."""
    targets = [p for p in (STUDIO_HOME / "cluster.json", STUDIO_HOME / "cluster_config.json") if p.is_file()]
    if not targets:
        return {"changed": False, "detail": "No cluster config file"}
    cfg_path = targets[0]
    try:
        orig = cfg_path.read_text(encoding="utf-8")
        if ":8788" not in orig and '"8788"' not in orig and " 8788" not in orig:
            return {"changed": False, "detail": "No legacy port 8788 found"}
        updated = orig.replace(":8788", ":8420").replace('"8788"', '"8420"')
        data = json.loads(updated)
        for node in data.get("nodes") or []:
            if isinstance(node, dict) and node.get("studio_port") == 8788:
                node["studio_port"] = 8420
        cfg_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return {"changed": True, "detail": "Migrated legacy port 8788 -> 8420 in cluster_config.json"}
    except Exception as exc:
        return {"changed": False, "error": str(exc)}


def enable_lan_sharing() -> dict[str, Any]:
    """User-triggered one-click repair: patch systemd unit to 0.0.0.0 and reload."""
    res = _patch_systemd_host_to_lan(restart=True)
    status = get_lan_readiness()
    return {
        "ok": "error" not in res,
        "changed": bool(res.get("changed")),
        "detail": res.get("detail") or res.get("error") or "",
        "readiness": status,
    }


def run_startup_migrations() -> dict[str, Any]:
    """Run all idempotent self-healing migrations on startup or post-update."""
    state = _load_state()
    applied: list[str] = []
    details: dict[str, Any] = {}

    # Always check systemd LAN host bind (even if schema_version is current)
    svc_res = _patch_systemd_host_to_lan(restart=False)
    details["systemd_lan_host"] = svc_res
    if svc_res.get("changed"):
        applied.append("patch_systemd_host_0_0_0_0")

    # Migrate legacy cluster port 8788 -> 8420
    port_res = _migrate_cluster_legacy_ports()
    details["cluster_ports"] = port_res
    if port_res.get("changed"):
        applied.append("migrate_cluster_port_8788_to_8420")

    state["schema_version"] = CURRENT_SCHEMA_VERSION
    existing = set(state.get("applied_migrations") or [])
    existing.update(applied)
    state["applied_migrations"] = sorted(existing)
    _save_state(state)

    return {
        "ok": True,
        "schema_version": CURRENT_SCHEMA_VERSION,
        "applied_now": applied,
        "details": details,
        "lan_readiness": get_lan_readiness(),
    }




def _ver_key(text: str) -> tuple[int, int, int]:
    s = str(text or "")
    m = re.search(r"v?(\d+)\.(\d+)\.(\d+)", s)
    if m:
        return (int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m2 = re.search(r"_v(\d)(\d)(\d+)(?:\b|$)", s, re.I)
    if m2:
        return (int(m2.group(1)), int(m2.group(2)), int(m2.group(3)))
    return (0, 0, 0)


def cleanup_old_downloads(
    current_version: str = "",
    scan_roots: list[Path] | None = None,
    active_pack: Path | None = None,
) -> dict[str, Any]:
    """Remove older Gemma release archives/folders from Downloads/Desktop/Documents.

    Strictly preserves ~/.local/share/gemma-studio, all personal files, chats,
    API keys, OAuth tokens, and the newest release archives matching current_version.
    """
    home = Path.home()
    roots = [r.resolve() for r in (scan_roots if scan_roots is not None else [home / "Downloads", home / "Desktop", home / "Documents"]) if r.is_dir()]
    live_resolved = STUDIO_HOME.resolve()
    pack_env = str(os.environ.get("GEMMA_ACTIVE_PACK") or "").strip()
    active_resolved = (active_pack.resolve() if active_pack else (Path(pack_env).resolve() if pack_env else None))

    def _protected(p: Path) -> bool:
        try:
            rp = p.resolve()
        except Exception:
            return True
        if rp == live_resolved or live_resolved in rp.parents:
            return True
        if active_resolved and (rp == active_resolved or active_resolved in rp.parents):
            return True
        return False

    cur_ver_path = Path(__file__).resolve().parents[1] / "VERSION"
    cur_v = _ver_key(current_version or (cur_ver_path.read_text(encoding="utf-8").strip() if cur_ver_path.is_file() else "0.0.0"))

    removed_dirs: list[str] = []
    removed_files: list[str] = []

    # 1. Remove older extracted Gemma_v* / Gemma-Suite-v* / gemma-studio-v* / gemma-bench-v* folders
    dir_pat = re.compile(r"^(Gemma_v\d+|Gemma-Suite-v\d|gemma-studio-v\d|gemma-bench-v\d)", re.I)
    for rdir in roots:
        for item in list(rdir.iterdir()):
            if not item.is_dir() or _protected(item):
                continue
            if dir_pat.match(item.name):
                dv = _ver_key(item.name)
                # Keep if folder is >= current version and no newer folder exists, else delete
                if dv == (0, 0, 0) or (cur_v != (0, 0, 0) and dv >= cur_v):
                    continue
                try:
                    shutil.rmtree(item, ignore_errors=False)
                    removed_dirs.append(str(item))
                except Exception:
                    pass

    # 2. Remove strictly older release zips / .sha256 / Release-Notes.pdf files
    families = {
        "master_zip": re.compile(r"^Gemma-Suite-v\d+\.\d+\.\d+.*\.zip(\.sha256)?$", re.I),
        "studio_zip": re.compile(r"^gemma-studio-v\d+\.\d+\.\d+\.zip(\.sha256)?$", re.I),
        "bench_zip": re.compile(r"^gemma-bench-v\d+\.\d+\.\d+\.zip(\.sha256)?$", re.I),
        "rn_pdf": re.compile(r"^Gemma-Suite-v\d+\.\d+\.\d+-Release-Notes\.pdf$", re.I),
    }
    grouped: dict[str, list[Path]] = {k: [] for k in families}
    for rdir in roots:
        for fp in rdir.rglob("*"):
            if not fp.is_file() or _protected(fp):
                continue
            for fam, pat in families.items():
                if pat.match(fp.name):
                    grouped[fam].append(fp)

    for fam, files in grouped.items():
        if not files:
            continue
        max_v = max([_ver_key(f.name) for f in files] + ([cur_v] if fam in ("master_zip", "studio_zip") and cur_v != (0, 0, 0) else []))
        for fp in sorted(set(files)):
            if _protected(fp):
                continue
            if _ver_key(fp.name) < max_v:
                try:
                    fp.unlink()
                    removed_files.append(str(fp))
                except Exception:
                    pass

    # 3. Clean up legacy unnumbered Desktop shortcuts (only when using default Desktop root)
    if scan_roots is None:
        desktop = home / "Desktop"
        for old_desk in (
            "Gemma-Update-Local.desktop",
            "Gemma-Verify-Shutdown.desktop",
            "Gemma-Publish-GitHub.desktop",
            "Gemma-Run-Smoke-Tests.desktop",
        ):
            dp = desktop / old_desk
            if dp.is_file() and not _protected(dp):
                try:
                    dp.unlink()
                    removed_files.append(str(dp))
                except Exception:
                    pass

    return {
        "ok": True,
        "removed_dirs_count": len(removed_dirs),
        "removed_files_count": len(removed_files),
        "removed_dirs": removed_dirs[:50],
        "removed_files": removed_files[:50],
    }

if __name__ == "__main__":
    import sys
    out = run_startup_migrations()
    if "--cleanup-downloads" in sys.argv:
        out["cleanup"] = cleanup_old_downloads()
    print(json.dumps(out, indent=2))
