#!/usr/bin/env python3
"""Gemma Studio Online & Local Update Engine (v10.5.2).

Supports two developer rollout feeds out of the box (stdlib only, zero extra deps):
  1. GitHub Releases API:
     https://api.github.com/repos/<owner>/<repo>/releases/latest
  2. Static update-manifest.json hosted anywhere:
     {"version": "10.5.2", "download_url": "https://.../gemma-studio-v10.5.2.zip", "sha256": "", "notes": "..."}
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Callable

APP_DIR = Path(__file__).resolve().parent
INSTALL_DIR = Path(os.environ.get("GEMMA_STUDIO_DATA_DIR", str(Path.home() / ".local" / "share" / "gemma-studio")))
USER_AGENT = f"Gemma-Studio-Updater/{(APP_DIR / 'VERSION').read_text(encoding='utf-8').strip() if (APP_DIR / 'VERSION').is_file() else '10.5.2'}"
DEFAULT_FEED_URL = "https://api.github.com/repos/slim420365/gemma-suite/releases/latest"


def parse_version(ver: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", str(ver or "0"))
    return tuple(int(n) for n in nums[:4]) if nums else (0,)


def get_current_version() -> str:
    for candidate in (INSTALL_DIR / "VERSION", APP_DIR / "VERSION"):
        if candidate.is_file():
            txt = candidate.read_text(encoding="utf-8").strip()
            if txt:
                return txt
    return "10.5.2"


def get_config_path() -> Path:
    if INSTALL_DIR.is_dir():
        return INSTALL_DIR / "update_config.json"
    return APP_DIR / "update_config.json"


def load_update_config() -> dict[str, Any]:
    default_cfg: dict[str, Any] = {
        "feed_url": DEFAULT_FEED_URL,
        "channel": "stable",
        "auto_check": True,
    }
    # Merge APP_DIR first (bundled default), then INSTALL_DIR — never let an older blank feed_url wipe the default
    merged = dict(default_cfg)
    for path in (APP_DIR / "update_config.json", INSTALL_DIR / "update_config.json"):
        if path.is_file():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    for k, v in data.items():
                        if k == "feed_url":
                            if str(v or "").strip():
                                merged["feed_url"] = str(v).strip()
                        elif v is not None:
                            merged[k] = v
            except Exception:
                pass
    if not str(merged.get("feed_url") or "").strip():
        merged["feed_url"] = DEFAULT_FEED_URL
    return merged


def save_update_config(feed_url: str, auto_check: bool = True, channel: str = "stable") -> dict[str, Any]:
    cfg = load_update_config()
    cfg["feed_url"] = feed_url.strip()
    cfg["auto_check"] = bool(auto_check)
    cfg["channel"] = (channel or "stable").strip() or "stable"
    target = get_config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    return cfg


def _fetch_json(url: str, timeout: float = 15.1) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/vnd.github+json, application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("Update feed did not return a JSON object.")
    return data


def _parse_feed_payload(data: dict[str, Any]) -> dict[str, Any]:
    if "tag_name" in data and "assets" in data:
        version = str(data.get("tag_name") or "").lstrip("vV").strip()
        assets = data.get("assets") or []
        zip_assets = [a for a in assets if str(a.get("name") or "").lower().endswith(".zip") and a.get("browser_download_url")]
        preferred = [a for a in zip_assets if str(a.get("name") or "").lower().startswith("gemma-studio")]
        chosen = preferred[0] if preferred else (zip_assets[0] if zip_assets else None)
        chosen_name = str(chosen.get("name") or "").lower() if chosen else ""
        download_url = str(chosen["browser_download_url"]) if chosen else ""
        sha256_val = ""
        # Prioritize exact matching sidecar (<chosen>.sha256), then gemma-studio*.sha256, then sha256sums.txt
        sha_candidates = [
            a for a in assets
            if a.get("browser_download_url") and (
                str(a.get("name") or "").lower() == f"{chosen_name}.sha256"
                or str(a.get("name") or "").lower().startswith("gemma-studio") and str(a.get("name") or "").lower().endswith(".sha256")
                or str(a.get("name") or "").lower() == "sha256sums.txt"
            )
        ]
        sha_candidates.sort(key=lambda a: (
            0 if str(a.get("name") or "").lower() == f"{chosen_name}.sha256" else (
                1 if str(a.get("name") or "").lower().startswith("gemma-studio") else 2
            )
        ))
        for asset in sha_candidates:
            try:
                sreq = urllib.request.Request(str(asset["browser_download_url"]), headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(sreq, timeout=8) as sresp:
                    body = sresp.read().decode("utf-8", errors="replace")
                m = None
                if chosen_name:
                    m = re.search(rf"([a-fA-F0-9]{{64}})\s+\*?{re.escape(chosen_name)}", body, re.IGNORECASE)
                if not m:
                    m = re.search(r"([a-fA-F0-9]{64})", body)
                if m:
                    sha256_val = m.group(1).lower()
                    break
            except Exception:
                pass
        return {
            "version": version,
            "download_url": download_url,
            "sha256": sha256_val,
            "notes": str(data.get("body") or data.get("name") or "").strip(),
            "published_at": str(data.get("published_at") or "").strip(),
            "html_url": str(data.get("html_url") or "").strip(),
            "source_type": "github_release",
        }
    version = str(data.get("version") or "").lstrip("vV").strip()
    download_url = str(data.get("download_url") or "").strip()
    return {
        "version": version,
        "download_url": download_url,
        "sha256": str(data.get("sha256") or "").strip().lower(),
        "notes": str(data.get("notes") or "").strip(),
        "published_at": str(data.get("published_at") or "").strip(),
        "source_type": "manifest",
    }


def check_for_updates(feed_url: str | None = None) -> dict[str, Any]:
    cfg = load_update_config()
    url = (feed_url if feed_url is not None else cfg.get("feed_url", "")).strip()
    current = get_current_version()
    if not url:
        return {
            "ok": True,
            "configured": False,
            "current_version": current,
            "latest_version": current,
            "update_available": False,
            "download_url": "",
            "sha256": "",
            "notes": "",
            "feed_url": "",
            "message": "No online update feed URL configured yet. Paste a GitHub Releases API URL or update-manifest.json URL to enable 1-click online updates.",
        }
    try:
        raw = _fetch_json(url)
        parsed = _parse_feed_payload(raw)
        latest = parsed["version"] or current
        has_update = parse_version(latest) > parse_version(current) and bool(parsed["download_url"])
        return {
            "ok": True,
            "configured": True,
            "current_version": current,
            "latest_version": latest,
            "update_available": has_update,
            "download_url": parsed["download_url"],
            "sha256": parsed["sha256"],
            "notes": parsed["notes"],
            "published_at": parsed["published_at"],
            "source_type": parsed["source_type"],
            "html_url": parsed.get("html_url", ""),
            "feed_url": url,
            "message": (
                f"Update v{latest} is available!"
                if has_update
                else (
                    f"You are up to date (v{current})."
                    if parsed["download_url"]
                    else f"Release v{latest} found, but no .zip download URL was attached."
                )
            ),
        }
    except urllib.error.URLError as exc:
        return {
            "ok": False,
            "configured": True,
            "current_version": current,
            "latest_version": current,
            "update_available": False,
            "feed_url": url,
            "error": f"Could not reach update feed: {exc.reason}",
        }
    except Exception as exc:
        return {
            "ok": False,
            "configured": True,
            "current_version": current,
            "latest_version": current,
            "update_available": False,
            "feed_url": url,
            "error": str(exc),
        }


def _safe_extract_zip(zip_path: Path, dest_dir: Path) -> None:
    dest_resolved = dest_dir.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            target = (dest_resolved / member.filename).resolve()
            if not str(target).startswith(str(dest_resolved) + os.sep) and target != dest_resolved:
                raise ValueError(f"Unsafe path in update archive: {member.filename}")
        zf.extractall(dest_resolved)


def _find_installer_script(extract_root: Path) -> Path:
    for pattern in (
        "**/app/scripts/gemma-studio-install.sh",
        "**/app/scripts/install-core.sh",
        "**/install-core.sh",
        "**/install.sh",
    ):
        matches = sorted(extract_root.glob(pattern))
        if matches:
            return matches[0]
    raise FileNotFoundError("No valid Gemma Studio installer found inside the update archive.")


def apply_zip_update(
    zip_path: Path,
    *,
    extra_flags: list[str] | None = None,
    log_cb: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    emit = log_cb or (lambda _msg: None)
    if not zip_path.is_file():
        return {"ok": False, "error": f"Update archive not found: {zip_path}"}

    tmp_dir = Path(tempfile.mkdtemp(prefix="gemma_studio_update_"))
    try:
        emit(f"Extracting update package ({zip_path.name})...")
        _safe_extract_zip(zip_path, tmp_dir)
        installer = _find_installer_script(tmp_dir)
        os.chmod(installer, 0o755)
        cmd = ["bash", str(installer), "--cli", *(extra_flags or [])]
        bk = backup_current_app(log_cb=emit)
        if not bk.get("ok"):
            emit(f"Note: rollback snapshot skipped ({bk.get('error')}).")
        emit(f"Running in-place update via {installer.name} (preserving chats & settings)...")
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            env={**os.environ, "GEMMA_GUI_INSTALL": "1"},
        )
        output_lines: list[str] = []
        assert proc.stdout is not None
        for line in proc.stdout:
            clean = line.rstrip("\n")
            output_lines.append(clean)
            emit(clean)
        rc = proc.wait()
        if rc != 0:
            return {"ok": False, "error": f"Update exited with code {rc}", "log": "\n".join(output_lines[-40:])}
        return {
            "ok": True,
            "new_version": get_current_version(),
            "log": "\n".join(output_lines[-40:]),
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def download_and_apply_update(
    download_url: str,
    *,
    expected_sha256: str = "",
    extra_flags: list[str] | None = None,
    log_cb: Callable[[str], None] | None = None,
    progress_cb: Callable[[float], None] | None = None,
) -> dict[str, Any]:
    emit = log_cb or (lambda _msg: None)
    if not download_url.strip():
        return {"ok": False, "error": "Missing download URL."}

    tmp_dir = Path(tempfile.mkdtemp(prefix="gemma_studio_dl_"))
    zip_path = tmp_dir / "gemma-studio-update.zip"
    try:
        emit(f"Downloading update from {download_url}...")
        req = urllib.request.Request(download_url, headers={"User-Agent": USER_AGENT})
        hasher = hashlib.sha256()
        with urllib.request.urlopen(req, timeout=60.0) as resp, open(zip_path, "wb") as out:
            total = int(resp.headers.get("Content-Length") or 0)
            downloaded = 0
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                out.write(chunk)
                hasher.update(chunk)
                downloaded += len(chunk)
                if total > 0 and progress_cb:
                    progress_cb(min(45.1, (downloaded / total) * 45.1))
        if expected_sha256:
            actual = hasher.hexdigest().lower()
            if actual != expected_sha256.strip().lower():
                return {
                    "ok": False,
                    "error": f"SHA-256 mismatch! Expected {expected_sha256[:12]}..., got {actual[:12]}...",
                }
            emit("✓ SHA-256 checksum verified.")
        if progress_cb:
            progress_cb(50.0)
        res = apply_zip_update(zip_path, extra_flags=extra_flags, log_cb=emit)
        if progress_cb and res.get("ok"):
            progress_cb(100.0)
        return res
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def get_install_root() -> Path:
    """Returns the parent installation directory (containing app/)."""
    return Path(__file__).resolve().parent.parent


def get_rollback_dir() -> Path:
    """Location of the single-slot previous-version backup (app.prev)."""
    return get_install_root() / "app.prev"


def has_rollback_backup() -> bool:
    prev = get_rollback_dir()
    return prev.is_dir() and (prev / "VERSION").is_file()


def get_rollback_version() -> str:
    vf = get_rollback_dir() / "VERSION"
    if vf.is_file():
        return vf.read_text(encoding="utf-8").strip()
    return ""


def backup_current_app(*, log_cb: Callable[[str], None] | None = None) -> dict[str, Any]:
    """Saves the current app/ directory to app.prev before overwriting."""
    emit = log_cb or (lambda _msg: None)
    app_dir = Path(__file__).resolve().parent
    prev_dir = get_rollback_dir()
    tmp_prev = prev_dir.with_name("app.prev.tmp")
    try:
        if tmp_prev.exists():
            shutil.rmtree(tmp_prev, ignore_errors=True)
        shutil.copytree(
            app_dir,
            tmp_prev,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".venv", "venv", "data"),
        )
        if prev_dir.exists():
            shutil.rmtree(prev_dir, ignore_errors=True)
        tmp_prev.rename(prev_dir)
        ver = get_rollback_version()
        emit(f"Saved rollback snapshot (v{ver}) to {prev_dir.name}.")
        return {"ok": True, "backup_version": ver, "path": str(prev_dir)}
    except Exception as exc:
        if tmp_prev.exists():
            shutil.rmtree(tmp_prev, ignore_errors=True)
        return {"ok": False, "error": str(exc)}


def rollback_last_update(*, log_cb: Callable[[str], None] | None = None) -> dict[str, Any]:
    """Restores app.prev back over app/ without touching user chats or settings."""
    emit = log_cb or (lambda _msg: None)
    prev_dir = get_rollback_dir()
    if not has_rollback_backup():
        return {"ok": False, "error": "No previous-version backup (app.prev) found."}
    app_dir = Path(__file__).resolve().parent
    target_ver = get_rollback_version()
    try:
        emit(f"Rolling back Gemma Studio to v{target_ver}...")
        for item in prev_dir.iterdir():
            dest = app_dir / item.name
            if item.is_dir():
                if dest.exists():
                    shutil.rmtree(dest, ignore_errors=True)
                shutil.copytree(item, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            else:
                shutil.copy2(item, dest)
        emit(f"✓ Rollback to v{target_ver} complete. Restart Gemma Studio to apply.")
        return {"ok": True, "restored_version": target_ver}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def collect_diagnostics() -> str:
    """Collects non-sensitive local diagnostics text for clipboard debugging."""
    import platform

    lines = [
        "=== Gemma Studio Diagnostics ===",
        f"Studio Version: {get_current_version()}",
        f"Rollback Backup: v{get_rollback_version()}" if has_rollback_backup() else "Rollback Backup: none",
        f"OS: {platform.system()} {platform.release()} ({platform.machine()})",
        f"Python: {platform.python_version()}",
        f"XDG_SESSION_TYPE: {os.environ.get('XDG_SESSION_TYPE', 'unset')}",
        f"WAYLAND_DISPLAY: {os.environ.get('WAYLAND_DISPLAY', 'unset')}",
        f"DISPLAY: {os.environ.get('DISPLAY', 'unset')}",
    ]
    try:
        import tkinter as _tk
        lines.append(f"Tk Version: {_tk.TkVersion}")
    except Exception as exc:
        lines.append(f"Tk Version: unavailable ({exc})")

    try:
        lines.append(f"Update Config: {json.dumps(load_update_config())}")
    except Exception as exc:
        lines.append(f"Update Config: error ({exc})")

    # Tail last 40 lines of installer/updater log if present
    log_path = Path("/tmp/gemma-studio-installer.log")
    if log_path.is_file():
        try:
            tail = log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-40:]
            lines.append("--- Last 40 lines of /tmp/gemma-studio-installer.log ---")
            lines.extend(tail)
        except Exception:
            pass
    else:
        lines.append("Installer Log: none found at /tmp/gemma-studio-installer.log")
    return "\n".join(lines)


def find_latest_bench_asset(feed_url: str | None = None) -> dict[str, Any]:
    """Queries GitHub Releases (or manifest) for the latest gemma-bench-v*.zip asset."""
    cfg = load_update_config()
    url = (feed_url if feed_url is not None else cfg.get("feed_url", "")).strip() or DEFAULT_FEED_URL
    data = _fetch_json(url)
    # Static external update-manifest.json support
    if isinstance(data.get("bench"), dict) and data["bench"].get("download_url"):
        b = data["bench"]
        return {
            "ok": True,
            "version": str(b.get("version") or "").lstrip("vV").strip(),
            "asset_name": str(b.get("asset_name") or "gemma-bench-latest.zip"),
            "download_url": str(b["download_url"]),
            "sha256": str(b.get("sha256") or "").strip().lower(),
        }
    # GitHub Releases API response
    assets = data.get("assets") or []
    best: dict[str, Any] | None = None
    best_ver = ""
    for a in assets:
        name = str(a.get("name") or "")
        m = re.match(r"gemma-bench-v?([0-9]+\.[0-9]+\.[0-9]+)\.zip$", name, re.I)
        if m and a.get("browser_download_url"):
            if parse_version(m.group(1)) >= parse_version(best_ver or "0.0.0"):
                best_ver = m.group(1)
                best = a
    if not best:
        return {"ok": False, "error": "No gemma-bench-v*.zip asset found in the latest release."}
    chosen_name = str(best["name"])
    sha_val = ""
    for a in assets:
        an = str(a.get("name") or "").lower()
        if an == f"{chosen_name.lower()}.sha256" and a.get("browser_download_url"):
            try:
                sreq = urllib.request.Request(str(a["browser_download_url"]), headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(sreq, timeout=8) as sresp:
                    body = sresp.read().decode("utf-8", errors="replace")
                sm = re.search(r"([a-fA-F0-9]{64})", body)
                if sm:
                    sha_val = sm.group(1).lower()
            except Exception:
                pass
            break
    return {
        "ok": True,
        "version": best_ver,
        "asset_name": chosen_name,
        "download_url": str(best["browser_download_url"]),
        "sha256": sha_val,
    }


def download_latest_bench(
    dest_path: Path,
    *,
    asset_info: dict[str, Any] | None = None,
    log_cb: Callable[[str], None] | None = None,
    progress_cb: Callable[[float], None] | None = None,
) -> dict[str, Any]:
    """Downloads the latest Gemma Bench zip to dest_path (for Ventoy/USB) with SHA-256 verification."""
    emit = log_cb or (lambda _msg: None)
    try:
        info = asset_info or find_latest_bench_asset()
        if not info.get("ok"):
            return info
        dl_url = str(info["download_url"])
        expected_sha = str(info.get("sha256") or "").strip().lower()
        emit(f"Downloading {info['asset_name']} from GitHub Releases...")
        req = urllib.request.Request(dl_url, headers={"User-Agent": USER_AGENT})
        hasher = hashlib.sha256()
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(req, timeout=60.0) as resp, open(dest_path, "wb") as out:
            total = int(resp.headers.get("Content-Length") or 0)
            done = 0
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                out.write(chunk)
                hasher.update(chunk)
                done += len(chunk)
                if total > 0 and progress_cb:
                    progress_cb(min(100.0, (done / total) * 100.0))
        actual = hasher.hexdigest().lower()
        if expected_sha and actual != expected_sha:
            dest_path.unlink(missing_ok=True)
            return {
                "ok": False,
                "error": f"SHA-256 mismatch! Expected {expected_sha[:12]}..., got {actual[:12]}...",
            }
        if expected_sha:
            emit("✓ Gemma Bench SHA-256 verified.")
        emit(f"✓ Saved {dest_path} — unzip it to any folder on your USB drive or computer and run Launch-Gemma-Bench.")
        return {"ok": True, "path": str(dest_path), "version": info.get("version", ""), "sha256": actual}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
