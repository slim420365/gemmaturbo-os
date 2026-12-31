"""Background tool-install job monitor, notification history feed, and prompt-driven missing-tool detector."""
from __future__ import annotations

import re
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable

_LOCK = threading.Lock()
_JOBS: dict[str, dict[str, Any]] = {}
_JOB_ORDER: list[str] = []
_NOTIFICATIONS: list[dict[str, Any]] = []
_MAX_NOTIFICATIONS = 120
_MAX_LOG_LINES = 140

# Cross-platform package manager ID maps (Windows winget & macOS Homebrew)
_WINGET_IDS: dict[str, str] = {
    "openscad": "OpenSCAD.OpenSCAD",
    "freecad": "FreeCAD.FreeCAD",
    "blender": "BlenderFoundation.Blender",
    "orcaslicer": "SoftFever.OrcaSlicer",
    "meshlab": "MeshLab.MeshLab",
    "ffmpeg": "Gyan.FFmpeg",
    "imagemagick": "ImageMagick.ImageMagick",
    "gimp": "GIMP.GIMP",
    "inkscape": "Inkscape.Inkscape",
    "audacity": "Audacity.Audacity",
    "kdenlive": "KDE.Kdenlive",
    "obs": "OBSProject.OBSStudio",
    "adb": "Google.PlatformTools",
    "git": "Git.Git",
    "vscode": "Microsoft.VisualStudioCode",
    "libreoffice": "TheDocumentFoundation.LibreOffice",
    "wireshark": "WiresharkFoundation.Wireshark",
    "tailscale": "tailscale.tailscale",
    "rustdesk": "RustDesk.RustDesk",
    "chrome": "Google.Chrome",
    "smartctl": "smartmontools.smartmontools",
}

_BREW_PKGS: dict[str, str] = {
    "openscad": "openscad",
    "freecad": "freecad",
    "blender": "blender",
    "orcaslicer": "orcaslicer",
    "ffmpeg": "ffmpeg",
    "imagemagick": "imagemagick",
    "gimp": "gimp",
    "inkscape": "inkscape",
    "audacity": "audacity",
    "adb": "android-platform-tools",
    "git": "git",
    "vscode": "visual-studio-code",
    "libreoffice": "libreoffice",
    "wireshark": "wireshark",
    "smartctl": "smartmontools",
    "pdftotext": "poppler",
}

# Keyword map -> (app_id, human reason, approximate footprint)
_PROMPT_TOOL_RULES: list[tuple[str, list[str], str, str]] = [
    ("openscad", [r"\bopenscad\b", r"\.scad\b", r"\bparametric\s+(?:3d|model|cad|part|bracket|enclosure|case|mount)", r"\b3d\s+(?:model|print|printable|part|bracket|enclosure)\b", r"\bexport\s+(?:to\s+)?stl\b", r"\bstl\s+file\b"], "Generates & renders parametric 3D CAD models (.scad → .stl).", "~150 MB"),
    ("freecad", [r"\bfreecad\b", r"\.step\b", r"\.fcstd\b", r"\bstep\s+file\b", r"\bsolid\s+cad\b"], "Creates & edits parametric STEP / solid CAD assemblies.", "~900 MB"),
    ("blender", [r"\bblender\b", r"\.blend\b", r"\b3d\s+(?:sculpt|render|animation|rig)\b"], "Handles 3D sculpting, mesh editing, and photoreal rendering.", "~850 MB"),
    ("orcaslicer", [r"\borcaslicer\b", r"\borca\s+slicer\b", r"\.3mf\b", r"\bslice\s+(?:for\s+)?(?:3d\s+)?print", r"\bgcode\b"], "Slices STL/3MF models into printer-ready G-code.", "~320 MB"),
    ("meshlab", [r"\bmeshlab\b", r"\bmesh\s+repair\b", r"\bdecimate\s+mesh\b"], "Inspects, repairs, and decimates 3D meshes.", "~120 MB"),
    ("ffmpeg", [r"\bffmpeg\b", r"\btranscode\b", r"\bconvert\s+(?:video|mp4|mkv|webm|audio|mp3|wav)\b", r"\bextract\s+audio\b", r"\btrim\s+video\b"], "Converts, trims, and extracts video & audio streams.", "~120 MB"),
    ("imagemagick", [r"\bimagemagick\b", r"\bmagick\b", r"\bbatch\s+resize\b", r"\bconvert\s+images?\b", r"\bwebp\s+to\s+png\b"], "Batch-converts, resizes, and edits raster images from CLI.", "~60 MB"),
    ("gimp", [r"\bgimp\b", r"\.xcf\b", r"\bphoto\s+retouch\b"], "Edits layered raster images and photos.", "~450 MB"),
    ("inkscape", [r"\binkscape\b", r"\bsvg\s+(?:edit|trace|laser|vector)\b", r"\bvectorize\b"], "Creates and edits scalable vector graphics (SVG).", "~320 MB"),
    ("audacity", [r"\baudacity\b", r"\bnoise\s+reduction\b", r"\bmaster\s+audio\b"], "Records and edits multi-track audio files.", "~120 MB"),
    ("kdenlive", [r"\bkdenlive\b", r"\bvideo\s+edit(?:or|ing)\b"], "Non-linear desktop video editor.", "~550 MB"),
    ("pdftotext", [r"\bpdftotext\b", r"\bpdfinfo\b", r"\bpoppler\b"], "Extracts text & metadata from local PDF files.", "~15 MB"),
    ("libreoffice", [r"\blibreoffice\b", r"\bsoffice\b", r"\bconvert\s+docx\b", r"\bconvert\s+xlsx\b"], "Opens and converts Office documents locally.", "~750 MB"),
    ("adb", [r"\badb\b", r"\bandroid\s+debug\b", r"\bsideload\s+apk\b", r"\bfastboot\b"], "Connects to Android devices for debugging & APK sideloading.", "~25 MB"),
    ("smartctl", [r"\bsmartctl\b", r"\bss?d\s+health\b", r"\bdrive\s+smart\b"], "Reads SMART health telemetry for SSDs and HDDs.", "~10 MB"),
    ("wireshark", [r"\bwireshark\b", r"\bpcap\b", r"\bpacket\s+capture\b"], "Captures and inspects network packets.", "~150 MB"),
    ("git", [r"\bgit\s+(?:clone|pull|push|commit|status)\b"], "Manages source-code repositories and cloning.", "~50 MB"),
]


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def add_notification(
    title: str,
    message: str,
    level: str = "info",
    category: str = "system",
    job_id: str | None = None,
) -> dict[str, Any]:
    """Record a notification in the unified Notification Center history."""
    lvl = level if level in ("info", "success", "warning", "error") else "info"
    entry = {
        "id": uuid.uuid4().hex[:10],
        "title": title,
        "message": message,
        "level": lvl,
        "category": category,
        "job_id": job_id,
        "timestamp": _now_iso(),
        "ts_epoch": time.time(),
        "read": False,
    }
    with _LOCK:
        _NOTIFICATIONS.insert(0, entry)
        if len(_NOTIFICATIONS) > _MAX_NOTIFICATIONS:
            del _NOTIFICATIONS[_MAX_NOTIFICATIONS:]
    return dict(entry)


def mark_all_read() -> dict[str, Any]:
    with _LOCK:
        count = 0
        for n in _NOTIFICATIONS:
            if not n["read"]:
                n["read"] = True
                count += 1
    return {"ok": True, "marked_read": count}


def clear_notifications(clear_finished_jobs: bool = True) -> dict[str, Any]:
    with _LOCK:
        _NOTIFICATIONS.clear()
        removed_jobs = 0
        if clear_finished_jobs:
            keep: list[str] = []
            for jid in _JOB_ORDER:
                j = _JOBS.get(jid)
                if j and j.get("status") in ("queued", "running"):
                    keep.append(jid)
                else:
                    _JOBS.pop(jid, None)
                    removed_jobs += 1
            _JOB_ORDER[:] = keep
    return {"ok": True, "removed_jobs": removed_jobs}


def get_snapshot() -> dict[str, Any]:
    with _LOCK:
        jobs = [_public_job(_JOBS[jid]) for jid in _JOB_ORDER if jid in _JOBS]
        notifs = [dict(n) for n in _NOTIFICATIONS]
        unread = sum(1 for n in _NOTIFICATIONS if not n["read"])
        active = sum(1 for j in jobs if j["status"] in ("queued", "running"))
    return {
        "ok": True,
        "jobs": jobs,
        "notifications": notifs,
        "unread_count": unread,
        "active_count": active,
    }


def get_job(job_id: str) -> dict[str, Any] | None:
    with _LOCK:
        j = _JOBS.get(job_id)
        return _public_job(j) if j else None


def _public_job(j: dict[str, Any]) -> dict[str, Any]:
    out = dict(j)
    out["logs"] = list(j.get("logs") or [])
    started = j.get("started_epoch") or time.time()
    ended = j.get("finished_epoch") or time.time()
    out["elapsed_sec"] = round(max(0.0, ended - started), 1)
    return out


def _parse_progress(line: str, current_pct: int, current_phase: str) -> tuple[int, str]:
    low = line.lower()
    # Explicit percentage e.g. "42%" or " 87 %"
    m = re.search(r"(\d{1,3})\s*%", line)
    if m:
        val = int(m.group(1))
        if 0 <= val <= 100:
            pct = max(current_pct, min(98, val))
            if "install" in low:
                return pct, "Installing packages"
            if "download" in low or "fetch" in low or "receiv" in low:
                return pct, "Downloading"
            return pct, current_phase
    if any(k in low for k in ("resolving", "looking for", "calculating", "reading package")):
        return max(current_pct, 15), "Resolving dependencies"
    if any(k in low for k in ("downloading", "fetching", "getting:", "pulling")):
        return max(current_pct, 35), "Downloading"
    if any(k in low for k in ("unpacking", "extracting", "preparing")):
        return max(current_pct, 65), "Unpacking"
    if any(k in low for k in ("installing", "setting up", "configuring", "verifying")):
        return max(current_pct, 82), "Installing"
    if any(k in low for k in ("complete!", "installation complete", "successfully installed", "done")):
        return 100, "Complete"
    return current_pct, current_phase


def _append_log(job_id: str, line: str) -> None:
    clean = line.rstrip("\r\n")
    if not clean:
        return
    with _LOCK:
        j = _JOBS.get(job_id)
        if not j:
            return
        logs = j["logs"]
        logs.append(clean)
        if len(logs) > _MAX_LOG_LINES:
            del logs[: len(logs) - _MAX_LOG_LINES]
        pct, phase = _parse_progress(clean, j["progress_pct"], j["phase"])
        j["progress_pct"] = pct
        j["phase"] = phase


def start_command_job(
    app_id: str,
    label: str,
    category: str,
    method: str,
    cmd: list[str],
    on_complete: Callable[[bool], None] | None = None,
) -> dict[str, Any]:
    """Spawn a background tool install process with live progress & notification updates."""
    # Prevent duplicate simultaneous installs of the same app
    with _LOCK:
        for jid in _JOB_ORDER:
            existing = _JOBS.get(jid)
            if existing and existing["app_id"] == app_id and existing["status"] in ("queued", "running"):
                return _public_job(existing)

        job_id = uuid.uuid4().hex[:10]
        now_e = time.time()
        job = {
            "id": job_id,
            "app_id": app_id,
            "label": label,
            "category": category,
            "method": method,
            "command": " ".join(cmd),
            "status": "running",
            "progress_pct": 8,
            "phase": "Starting installer",
            "logs": [f"$ {' '.join(cmd)}"],
            "error": "",
            "started_at": _now_iso(),
            "started_epoch": now_e,
            "finished_at": None,
            "finished_epoch": None,
            "rescan_ready": False,
        }
        _JOBS[job_id] = job
        _JOB_ORDER.insert(0, job_id)
        if len(_JOB_ORDER) > 40:
            old_id = _JOB_ORDER.pop()
            _JOBS.pop(old_id, None)

    add_notification(
        title=f"Installing {label}",
        message=f"Started via {method}. Track live progress & logs in the Notification Center.",
        level="info",
        category="install",
        job_id=job_id,
    )

    def _runner() -> None:
        from . import sleep_inhibitor
        sleep_inhibitor.acquire()
        ok = False
        err_msg = ""
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            assert proc.stdout is not None
            for line in proc.stdout:
                _append_log(job_id, line)
            rc = proc.wait()
            ok = rc == 0
            if not ok:
                err_msg = "Install canceled or administrator permission denied." if rc in (126, 127) and method in ("dnf", "apt") else f"Installer exited with code {rc}"
        except Exception as exc:
            err_msg = str(exc)
            _append_log(job_id, f"ERROR: {err_msg}")

        sleep_inhibitor.release()
        with _LOCK:
            j = _JOBS.get(job_id)
            if j:
                j["status"] = "completed" if ok else "failed"
                j["progress_pct"] = 100 if ok else j["progress_pct"]
                j["phase"] = "Complete — ready to rescan" if ok else "Failed"
                j["error"] = err_msg
                j["finished_at"] = _now_iso()
                j["finished_epoch"] = time.time()
                j["rescan_ready"] = ok

        if on_complete:
            try:
                on_complete(ok)
            except Exception:
                pass

        if ok:
            add_notification(
                title=f"{label} installed",
                message=f"Finished installing via {method}. Desktop apps list is ready to rescan.",
                level="success",
                category="install",
                job_id=job_id,
            )
        else:
            add_notification(
                title=f"{label} install failed",
                message=err_msg or f"Could not complete {method} install. Open logs for details.",
                level="error",
                category="install",
                job_id=job_id,
            )

    threading.Thread(target=_runner, daemon=True).start()
    return get_job(job_id) or {}


def resolve_install_command(spec: dict[str, Any]) -> tuple[str, list[str] | None, str]:
    """Pick the best non-interactive install command for the current OS & package manager."""
    fp_list = spec.get("flatpaks") or []
    pkg = spec.get("pkg") or ""
    label = spec.get("label") or spec.get("id") or "tool"

    if fp_list and shutil.which("flatpak"):
        fp_id = fp_list[0]
        has_user_flathub = False
        try:
            r = subprocess.run(
                ["flatpak", "remotes", "--user", "--columns=name"],
                capture_output=True, text=True, timeout=3,
            )
            has_user_flathub = "flathub" in (r.stdout or "").lower()
        except Exception:
            pass
        cmd = (
            ["flatpak", "install", "--user", "-y", "--noninteractive", "flathub", fp_id]
            if has_user_flathub
            else ["flatpak", "install", "-y", "--noninteractive", "flathub", fp_id]
        )
        return ("flatpak", cmd, " ".join(cmd))

    aid = (spec.get("id") or "").lower()
    wpkg = _WINGET_IDS.get(aid) or pkg
    if wpkg and shutil.which("winget"):
        cmd = ["winget", "install", "--id", wpkg, "--accept-source-agreements", "--accept-package-agreements", "-e"]
        return ("winget", cmd, " ".join(cmd))

    bpkg = _BREW_PKGS.get(aid) or pkg
    if bpkg and shutil.which("brew"):
        cmd = ["brew", "install", bpkg]
        return ("brew", cmd, " ".join(cmd))

    if pkg and shutil.which("pkexec") and shutil.which("dnf"):
        cmd = ["pkexec", "dnf", "install", "-y", pkg]
        return ("dnf", cmd, f"sudo dnf install -y {pkg}")

    if pkg and shutil.which("pkexec") and shutil.which("apt-get"):
        cmd = ["pkexec", "apt-get", "install", "-y", pkg]
        return ("apt", cmd, f"sudo apt install -y {pkg}")

    if pkg and shutil.which("dnf"):
        return ("manual", None, f"sudo dnf install -y {pkg}")
    if pkg and shutil.which("apt"):
        return ("manual", None, f"sudo apt install -y {pkg}")
    if fp_list:
        return ("manual", None, f"flatpak install flathub {fp_list[0]}")
    return ("manual", None, f"Install {label} from your OS app store")


def detect_missing_tools_for_prompt(
    prompt_text: str,
    curated_apps: list[dict[str, Any]],
    is_installed_fn: Callable[[dict[str, Any]], bool],
) -> list[dict[str, Any]]:
    """Return missing tools genuinely helpful for a user prompt (never auto-installs)."""
    text = (prompt_text or "").strip().lower()
    if len(text) < 4:
        return []

    by_id = {a["id"]: a for a in curated_apps}
    suggestions: list[dict[str, Any]] = []
    seen: set[str] = set()

    for app_id, patterns, reason, size_hint in _PROMPT_TOOL_RULES:
        if app_id in seen:
            continue
        spec = by_id.get(app_id)
        if not spec:
            continue
        if not any(re.search(pat, text, re.I) for pat in patterns):
            continue
        seen.add(app_id)
        try:
            if is_installed_fn(spec):
                continue
        except Exception:
            pass
        method, _cmd, cmd_hint = resolve_install_command(spec)
        suggestions.append({
            "id": app_id,
            "label": spec["label"],
            "category": spec.get("category", "Tools"),
            "reason": reason,
            "size_hint": size_hint,
            "method": method,
            "command_hint": cmd_hint,
        })
        if len(suggestions) >= 3:
            break

    return suggestions
