"""Universal Fedora Desktop, Creative Suite, Dev/Android, Office/PDF, Sync & Bench Integrations.

Gives Gemma on-demand access to all installed software and creative tools on the user's Fedora machine:
- Dynamic discovery & launch of ANY installed RPM or Flatpak desktop application (.desktop + flatpak list)
- Creative & Media CLI automation (ImageMagick, Inkscape, FFmpeg, GIMP, Krita, Kdenlive, Audacity, OBS)
- Dev, Android Studio, Gradle, ADB (Pixel / handhelds), Git & Workspace file read/write/run
- Office, PDF extraction (Okular, ONLYOFFICE, LibreOffice, pdftotext/pypdf) & Wayland clipboard (wl-copy/wl-paste)
- Sync, Networking & Bench Diagnostics (SyncThing, Tailscale, KDE Connect/GSConnect, SMART SSD, sensors, brightness)
"""

from __future__ import annotations

import configparser
import json
import os
import re
import shlex
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

WORKSPACE_ROOTS = [
    Path.home() / "Workspace",
    Path.home() / "AndroidStudioProjects",
]

# ---- Tool IDs grouped by domain for zero-overhead Smart On-Demand Injection ----

APP_LAUNCHER_TOOL_IDS = {"app_discover", "app_launch"}
CREATIVE_TOOL_IDS = {"creative_image_edit", "creative_media_ffmpeg", "creative_gimp_batch"}
DEV_TOOL_IDS = {"workspace_files", "dev_git", "dev_android_adb", "dev_run_script"}
OFFICE_TOOL_IDS = {"office_pdf_extract", "desktop_clipboard"}
SYSNET_TOOL_IDS = {"net_devices_sync", "bench_diagnostics"}

DESKTOP_TOOL_IDS = (
    APP_LAUNCHER_TOOL_IDS
    | CREATIVE_TOOL_IDS
    | DEV_TOOL_IDS
    | OFFICE_TOOL_IDS
    | SYSNET_TOOL_IDS
)

DESKTOP_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    # --- Universal App Discovery & Launcher ---
    {
        "id": "app_discover",
        "label": "Discover Installed Apps",
        "category": "apps",
        "description": "Scan and search ALL installed Fedora desktop apps, Flatpaks, creative tools, and CLI utilities.",
        "schema": {
            "type": "function",
            "function": {
                "name": "app_discover",
                "description": "Search or list installed applications on this Fedora computer (Flatpaks, native GUI apps, creative tools, dev tools). Use before launching an unfamiliar app.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Optional filter keyword (e.g. 'video', 'photo', 'android', 'pdf', 'music', 'gimp'). Leave empty for a categorized overview."},
                    },
                },
            },
        },
    },
    {
        "id": "app_launch",
        "label": "Launch Any Desktop App",
        "category": "apps",
        "description": "Open any installed Fedora app (GUI or Flatpak) or open a local file/URL in a specific app or default handler.",
        "schema": {
            "type": "function",
            "function": {
                "name": "app_launch",
                "description": "Launch any installed Fedora application by name or ID (e.g. 'Android Studio', 'ONLYOFFICE', 'Okular', 'GIMP', 'Inkscape', 'Kdenlive', 'Audacity', 'Chrome', 'Cider', 'VacuumTube', 'RustDesk', 'Wireshark', 'Flatseal', 'default'), optionally with a file path or URL.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "app": {"type": "string", "description": "App name, binary, Flatpak ID, or 'default' (uses xdg-open)."},
                        "target": {"type": "string", "description": "Optional file path (inside ~) or http(s) URL to open in that app."},
                    },
                    "required": ["app"],
                },
            },
        },
    },
    # --- Creative & Media Tools ---
    {
        "id": "creative_image_edit",
        "label": "Image & SVG Studio (ImageMagick / Inkscape)",
        "category": "creative",
        "description": "Resize, crop, convert, set print DPI (e.g. 600 DPI), inspect images, or export SVG to PNG/PDF headlessly.",
        "schema": {
            "type": "function",
            "function": {
                "name": "creative_image_edit",
                "description": "Process an image or SVG inside ~ using ImageMagick (magick/convert) or Inkscape CLI.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "description": "One of: info, convert, resize, set_dpi, svg_export"},
                        "input_path": {"type": "string", "description": "Input image/SVG path inside ~."},
                        "output_path": {"type": "string", "description": "Output file path inside ~ (required for convert/resize/set_dpi/svg_export)."},
                        "width": {"type": "integer", "description": "Target width in pixels (for resize or svg_export)."},
                        "height": {"type": "integer", "description": "Target height in pixels (optional)."},
                        "dpi": {"type": "integer", "description": "Target DPI (e.g. 300 or 600 for print cards / SVG export)."},
                    },
                    "required": ["action", "input_path"],
                },
            },
        },
    },
    {
        "id": "creative_media_ffmpeg",
        "label": "Video & Audio Studio (FFmpeg)",
        "category": "creative",
        "description": "Inspect video/audio specs, trim clips, extract audio, grab thumbnails, or compress videos via FFmpeg.",
        "schema": {
            "type": "function",
            "function": {
                "name": "creative_media_ffmpeg",
                "description": "Run safe FFmpeg/FFprobe operations on media files inside ~.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "description": "One of: probe, trim, extract_audio, thumbnail, compress"},
                        "input_path": {"type": "string", "description": "Input media path inside ~."},
                        "output_path": {"type": "string", "description": "Output path inside ~ (for trim, extract_audio, thumbnail, compress)."},
                        "start": {"type": "string", "description": "Start timestamp e.g. '00:00:05' (for trim/thumbnail)."},
                        "duration": {"type": "string", "description": "Clip duration e.g. '00:00:30' (for trim)."},
                    },
                    "required": ["action", "input_path"],
                },
            },
        },
    },
    {
        "id": "creative_gimp_batch",
        "label": "GIMP / Krita / Creative Launch",
        "category": "creative",
        "description": "Open an image/project in GIMP, Krita, Inkscape, Kdenlive, Audacity, or Darktable (or run GIMP Script-Fu batch).",
        "schema": {
            "type": "function",
            "function": {
                "name": "creative_gimp_batch",
                "description": "Open a creative project file in GIMP, Krita, Inkscape, Kdenlive, Audacity, or Darktable, or run a headless GIMP batch expression.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "app": {"type": "string", "description": "Creative app: gimp, krita, inkscape, kdenlive, audacity, darktable, obs"},
                        "file_path": {"type": "string", "description": "Optional project/media file inside ~."},
                        "gimp_batch": {"type": "string", "description": "Optional headless GIMP Script-Fu expression (only when app='gimp')."},
                    },
                    "required": ["app"],
                },
            },
        },
    },
    # --- Dev, Android Studio, ADB & Workspace ---
    {
        "id": "workspace_files",
        "label": "Workspace Files (Read/Write/Search)",
        "category": "dev",
        "description": "List, search, or write code/text files inside ~/Workspace or ~/AndroidStudioProjects (e.g. Caliber Planner).",
        "schema": {
            "type": "function",
            "function": {
                "name": "workspace_files",
                "description": "List files, find files by glob, or write/create a file inside ~/Workspace or ~/AndroidStudioProjects.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "description": "One of: list, find, write"},
                        "path": {"type": "string", "description": "Relative to ~/Workspace or absolute path inside ~/Workspace or ~/AndroidStudioProjects."},
                        "pattern": {"type": "string", "description": "Glob pattern for 'find' (e.g. '*.kt', '*.py', '*.stl')."},
                        "content": {"type": "string", "description": "Text content to write (required when action='write')."},
                    },
                    "required": ["action"],
                },
            },
        },
    },
    {
        "id": "dev_git",
        "label": "Git Repository Control",
        "category": "dev",
        "description": "Run safe Git commands (status, diff, log, branch, commit) inside a workspace project repo.",
        "schema": {
            "type": "function",
            "function": {
                "name": "dev_git",
                "description": "Run a Git command inside a repository under ~/Workspace or ~/AndroidStudioProjects.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "repo_path": {"type": "string", "description": "Path to the git repo inside ~/Workspace or ~/AndroidStudioProjects."},
                        "action": {"type": "string", "description": "One of: status, diff, log, branch, commit"},
                        "message": {"type": "string", "description": "Commit message (only when action='commit'; stages modified tracked files and commits)."},
                    },
                    "required": ["repo_path", "action"],
                },
            },
        },
    },
    {
        "id": "dev_android_adb",
        "label": "Android Studio / Gradle / ADB",
        "category": "dev",
        "description": "Manage connected Android devices via ADB (Pixel/handhelds), install APKs, grab logcat, or run Gradle builds.",
        "schema": {
            "type": "function",
            "function": {
                "name": "dev_android_adb",
                "description": "Run ADB device commands or Gradle builds for Android Studio projects (like ExCaliber / Caliber Planner).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "description": "One of: devices, logcat, install_apk, screencap, push, pull, gradle_build"},
                        "path": {"type": "string", "description": "APK path (install_apk), local file path (push/pull), or Android project dir (gradle_build)."},
                        "remote_path": {"type": "string", "description": "Device path on Android (for push/pull)."},
                        "gradle_task": {"type": "string", "description": "Gradle task (default 'assembleDebug', only for gradle_build)."},
                    },
                    "required": ["action"],
                },
            },
        },
    },
    {
        "id": "dev_run_script",
        "label": "Run Local Python / Bash Script",
        "category": "dev",
        "description": "Save and execute a Python 3 or Bash automation script inside ~/Workspace/Gemma_Scripts.",
        "schema": {
            "type": "function",
            "function": {
                "name": "dev_run_script",
                "description": "Execute a Python 3 or Bash script safely inside ~/Workspace/Gemma_Scripts (60s timeout) and return stdout/stderr.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "language": {"type": "string", "description": "'python' or 'bash'"},
                        "filename": {"type": "string", "description": "Short script filename e.g. 'calc_resistors.py'"},
                        "code": {"type": "string", "description": "Complete script source code."},
                    },
                    "required": ["language", "code"],
                },
            },
        },
    },
    # --- Office, PDF & Clipboard ---
    {
        "id": "office_pdf_extract",
        "label": "PDF & Office Suite (Okular / ONLYOFFICE)",
        "category": "office",
        "description": "Extract text/metadata from PDFs, convert Office docs via LibreOffice, or open docs in Okular / ONLYOFFICE.",
        "schema": {
            "type": "function",
            "function": {
                "name": "office_pdf_extract",
                "description": "Read/extract text from a PDF inside ~, convert an Office document to PDF, or open a document in Okular or ONLYOFFICE.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "description": "One of: extract_text, pdf_info, open_okular, open_onlyoffice, convert_to_pdf"},
                        "file_path": {"type": "string", "description": "Document or PDF path inside ~."},
                        "max_pages": {"type": "integer", "description": "Max PDF pages to extract (default 10)."},
                    },
                    "required": ["action", "file_path"],
                },
            },
        },
    },
    {
        "id": "desktop_clipboard",
        "label": "Wayland Clipboard (wl-copy / wl-paste)",
        "category": "office",
        "description": "Read text from your Fedora Wayland clipboard or copy Gemma's output straight to your clipboard.",
        "schema": {
            "type": "function",
            "function": {
                "name": "desktop_clipboard",
                "description": "Read or write the Fedora Wayland clipboard via wl-paste / wl-copy.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "description": "'read' or 'write'"},
                        "text": {"type": "string", "description": "Text to copy to clipboard (required when action='write')."},
                    },
                    "required": ["action"],
                },
            },
        },
    },
    # --- Sync, Remote, Networking & Bench Diagnostics ---
    {
        "id": "net_devices_sync",
        "label": "Tailscale, SyncThing & KDE Connect",
        "category": "sysnet",
        "description": "Check Tailscale mesh nodes, SyncThing status, or ping/send files to your Pixel or handheld via KDE Connect.",
        "schema": {
            "type": "function",
            "function": {
                "name": "net_devices_sync",
                "description": "Interact with Tailscale, SyncThing, or KDE Connect/GSConnect devices.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "description": "One of: tailscale_status, syncthing_status, kdeconnect_list, kdeconnect_ping, kdeconnect_share"},
                        "device_id": {"type": "string", "description": "KDE Connect device ID or name (for ping/share)."},
                        "file_or_text": {"type": "string", "description": "File path inside ~ or text message to share via KDE Connect."},
                    },
                    "required": ["action"],
                },
            },
        },
    },
    {
        "id": "bench_diagnostics",
        "label": "Hardware & Bench Diagnostics",
        "category": "sysnet",
        "description": "Check CPU/GPU thermals, SSD SMART health, display brightness, or network interface status on Fedora.",
        "schema": {
            "type": "function",
            "function": {
                "name": "bench_diagnostics",
                "description": "Run safe read-only Fedora hardware & bench diagnostics (thermals, ssd_health, brightness, network).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "check": {"type": "string", "description": "One of: thermals, ssd_health, brightness, network, all"},
                    },
                    "required": ["check"],
                },
            },
        },
    },
]


# ---- Cached App Discovery (Zero Overhead) ----

_APP_CACHE: dict[str, Any] = {"ts": 0.0, "data": None}
_CACHE_TTL_SEC = 86400.0


def _overrides_file() -> Path:
    base = Path(os.environ.get("GEMMA_STUDIO_DATA_DIR") or (Path.home() / ".local/share/gemma-studio"))
    base.mkdir(parents=True, exist_ok=True)
    return base / "app_overrides.json"


def get_app_overrides() -> dict[str, str]:
    f = _overrides_file()
    if not f.exists():
        return {}
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
        return {str(k): str(v) for k, v in data.items() if k and v} if isinstance(data, dict) else {}
    except Exception:
        return {}


def set_app_override(app_id: str, custom_path: str) -> dict[str, Any]:
    aid = (app_id or "").strip().lower()
    cp = (custom_path or "").strip()
    if not aid:
        raise ValueError("app_id is required.")
    if not cp:
        raise ValueError("Provide a binary path, AppImage, command name, Flatpak ID, or GNOME extension path.")
    ov = get_app_overrides()
    ov[aid] = cp
    f = _overrides_file()
    f.write_text(json.dumps(ov, indent=2), encoding="utf-8")
    try:
        os.chmod(f, 0o600)
    except Exception:
        pass
    _APP_CACHE["data"] = None
    return {"app_id": aid, "custom_path": cp, "saved": True}


def clear_app_override(app_id: str) -> dict[str, Any]:
    aid = (app_id or "").strip().lower()
    ov = get_app_overrides()
    removed = ov.pop(aid, None) is not None
    f = _overrides_file()
    f.write_text(json.dumps(ov, indent=2), encoding="utf-8")
    _APP_CACHE["data"] = None
    return {"app_id": aid, "removed": removed}


def _detect_gsconnect() -> tuple[str, str]:
    """Detect GSConnect (GNOME Shell extension) or KDE Connect on Ubuntu & Fedora."""
    ext_uuid = "gsconnect@andyholmes.github.io"
    ext_dirs = [
        Path.home() / ".local/share/gnome-shell/extensions" / ext_uuid,
        Path("/usr/share/gnome-shell/extensions") / ext_uuid,
        Path("/usr/local/share/gnome-shell/extensions") / ext_uuid,
    ]
    for d in ext_dirs:
        if d.exists():
            return ("gsconnect", ext_uuid)
    if shutil.which("gnome-extensions"):
        try:
            r = subprocess.run(["gnome-extensions", "info", ext_uuid], capture_output=True, text=True, timeout=3)
            if r.returncode == 0 and ext_uuid in (r.stdout or ""):
                return ("gsconnect", ext_uuid)
        except Exception:
            pass
    if shutil.which("gapplication"):
        try:
            r = subprocess.run(["gapplication", "list-apps"], capture_output=True, text=True, timeout=3)
            if "GSConnect" in (r.stdout or ""):
                return ("gsconnect", ext_uuid)
        except Exception:
            pass
    for b in ("kdeconnect-cli", "kdeconnect-app", "kdeconnect-indicator"):
        p = shutil.which(b)
        if p:
            return ("native", Path(p).name)
    return ("none", "")


CURATED_APPS: list[dict[str, Any]] = [
    # 3D CAD & Printing
    {"id": "freecad", "label": "FreeCAD", "category": "3D CAD & Printing", "bins": ["freecad", "FreeCAD", "freecadcmd"], "flatpaks": ["org.freecad.FreeCAD", "org.freecadweb.FreeCAD"], "pkg": "freecad", "match": ["freecad"]},
    {"id": "blender", "label": "Blender", "category": "3D CAD & Printing", "bins": ["blender"], "flatpaks": ["org.blender.Blender"], "pkg": "blender", "match": ["blender"]},
    {"id": "orcaslicer", "label": "OrcaSlicer", "category": "3D CAD & Printing", "bins": ["orca-slicer", "OrcaSlicer", "orcaslicer"], "flatpaks": ["io.github.softfever.OrcaSlicer", "com.orcaslicer.OrcaSlicer"], "pkg": "", "match": ["orcaslicer", "orca-slicer", "orca_slicer", "orca slicer"]},
    {"id": "openscad", "label": "OpenSCAD", "category": "3D CAD & Printing", "bins": ["openscad"], "flatpaks": ["org.openscad.OpenSCAD"], "pkg": "openscad", "match": ["openscad"]},
    {"id": "meshlab", "label": "MeshLab", "category": "3D CAD & Printing", "bins": ["meshlab"], "flatpaks": ["net.meshlab.MeshLab"], "pkg": "meshlab", "match": ["meshlab"]},
    # Creative & Media
    {"id": "gimp", "label": "GIMP", "category": "Creative & Media", "bins": ["gimp"], "flatpaks": ["org.gimp.GIMP"], "pkg": "gimp", "match": ["gimp"]},
    {"id": "inkscape", "label": "Inkscape", "category": "Creative & Media", "bins": ["inkscape"], "flatpaks": ["org.inkscape.Inkscape"], "pkg": "inkscape", "match": ["inkscape"]},
    {"id": "krita", "label": "Krita", "category": "Creative & Media", "bins": ["krita"], "flatpaks": ["org.kde.krita"], "pkg": "krita", "match": ["krita"]},
    {"id": "kdenlive", "label": "Kdenlive", "category": "Creative & Media", "bins": ["kdenlive"], "flatpaks": ["org.kde.kdenlive"], "pkg": "kdenlive", "match": ["kdenlive"]},
    {"id": "audacity", "label": "Audacity", "category": "Creative & Media", "bins": ["audacity"], "flatpaks": ["org.audacityteam.Audacity"], "pkg": "audacity", "match": ["audacity"]},
    {"id": "darktable", "label": "Darktable", "category": "Creative & Media", "bins": ["darktable"], "flatpaks": ["org.darktable.Darktable"], "pkg": "darktable", "match": ["darktable"]},
    {"id": "obs", "label": "OBS Studio", "category": "Creative & Media", "bins": ["obs"], "flatpaks": ["com.obsproject.Studio"], "pkg": "obs-studio", "match": ["obs studio", "obsproject", "obs-studio"]},
    {"id": "imagemagick", "label": "ImageMagick", "category": "Creative & Media", "bins": ["magick", "convert"], "flatpaks": [], "pkg": "imagemagick", "match": ["imagemagick"]},
    {"id": "ffmpeg", "label": "FFmpeg", "category": "Creative & Media", "bins": ["ffmpeg"], "flatpaks": [], "pkg": "ffmpeg", "match": ["ffmpeg"]},
    # Dev & Android
    {"id": "android_studio", "label": "Android Studio", "category": "Dev & Android", "bins": ["android-studio", "studio.sh"], "flatpaks": ["com.google.AndroidStudio"], "pkg": "", "match": ["android studio", "android-studio", "androidstudio"]},
    {"id": "adb", "label": "Android ADB", "category": "Dev & Android", "bins": ["adb"], "flatpaks": [], "pkg": "adb", "match": []},
    {"id": "git", "label": "Git", "category": "Dev & Android", "bins": ["git"], "flatpaks": [], "pkg": "git", "match": []},
    {"id": "vscode", "label": "VS Code", "category": "Dev & Android", "bins": ["code"], "flatpaks": ["com.visualstudio.code"], "pkg": "", "match": ["visual studio code", "vscode"]},
    {"id": "python3", "label": "Python 3", "category": "Dev & Android", "bins": ["python3"], "flatpaks": [], "pkg": "python3", "match": []},
    # Office & PDF
    {"id": "onlyoffice", "label": "ONLYOFFICE Editors", "category": "Office & PDF", "bins": ["onlyoffice-desktopeditors"], "flatpaks": ["org.onlyoffice.desktopeditors"], "pkg": "", "match": ["onlyoffice"]},
    {"id": "okular", "label": "Okular PDF", "category": "Office & PDF", "bins": ["okular"], "flatpaks": ["org.kde.okular"], "pkg": "okular", "match": ["okular"]},
    {"id": "libreoffice", "label": "LibreOffice", "category": "Office & PDF", "bins": ["libreoffice", "soffice"], "flatpaks": ["org.libreoffice.LibreOffice"], "pkg": "libreoffice", "match": ["libreoffice"]},
    {"id": "pdftotext", "label": "PDF Tools (Poppler)", "category": "Office & PDF", "bins": ["pdftotext"], "flatpaks": [], "pkg": "poppler-utils", "match": []},
    # Sync, Remote, Networking & Bench
    {"id": "kdeconnect", "label": "GSConnect / KDE Connect", "category": "Sync, Remote & Bench", "bins": ["kdeconnect-cli", "kdeconnect-app"], "flatpaks": ["org.kde.kdeconnect"], "pkg": "kdeconnect", "match": ["gsconnect", "kdeconnect", "kde connect"]},
    {"id": "syncthing", "label": "SyncThing / SyncThingy", "category": "Sync, Remote & Bench", "bins": ["syncthing"], "flatpaks": ["com.github.zocker_160.SyncThingy"], "pkg": "syncthing", "match": ["syncthing", "syncthingy"]},
    {"id": "tailscale", "label": "Tailscale VPN", "category": "Sync, Remote & Bench", "bins": ["tailscale"], "flatpaks": [], "pkg": "tailscale", "match": ["tailscale"]},
    {"id": "rustdesk", "label": "RustDesk", "category": "Sync, Remote & Bench", "bins": ["rustdesk"], "flatpaks": ["com.rustdesk.RustDesk"], "pkg": "", "match": ["rustdesk"]},
    {"id": "wireshark", "label": "Wireshark", "category": "Sync, Remote & Bench", "bins": ["wireshark"], "flatpaks": [], "pkg": "wireshark", "match": ["wireshark"]},
    {"id": "smartctl", "label": "SMART SSD Health", "category": "Sync, Remote & Bench", "bins": ["smartctl"], "flatpaks": [], "pkg": "smartmontools", "match": []},
    {"id": "wl_copy", "label": "Wayland Clipboard", "category": "Sync, Remote & Bench", "bins": ["wl-copy"], "flatpaks": [], "pkg": "wl-clipboard", "match": []},
    {"id": "cpu_x", "label": "CPU-X", "category": "Sync, Remote & Bench", "bins": ["cpu-x"], "flatpaks": ["io.github.thetumultuousunicornofdarkness.cpu-x"], "pkg": "cpu-x", "match": ["cpu-x"]},
    {"id": "chrome", "label": "Google Chrome", "category": "Sync, Remote & Bench", "bins": ["google-chrome", "google-chrome-stable"], "flatpaks": ["com.google.Chrome"], "pkg": "", "match": ["google chrome", "google-chrome"]},
    {"id": "cider", "label": "Cider Music", "category": "Sync, Remote & Bench", "bins": ["cider"], "flatpaks": ["sh.cider.Cider"], "pkg": "", "match": ["cider"]},
    {"id": "vacuumtube", "label": "VacuumTube", "category": "Sync, Remote & Bench", "bins": [], "flatpaks": ["rocks.shy.VacuumTube"], "pkg": "", "match": ["vacuumtube"]},
    {"id": "flatseal", "label": "Flatseal", "category": "Sync, Remote & Bench", "bins": [], "flatpaks": ["com.github.tchx84.Flatseal"], "pkg": "", "match": ["flatseal"]},
]


def _list_installed_flatpaks() -> dict[str, str]:
    """Return {app_id: display_name} for all installed Flatpaks (user + system)."""
    if not shutil.which("flatpak"):
        return {}
    try:
        r = subprocess.run(
            ["flatpak", "list", "--app", "--columns=application,name"],
            capture_output=True, text=True, timeout=5,
        )
        out: dict[str, str] = {}
        for line in r.stdout.splitlines():
            parts = line.split("\t")
            if parts and parts[0].strip():
                app_id = parts[0].strip()
                out[app_id] = parts[1].strip() if len(parts) > 1 and parts[1].strip() else app_id.rsplit(".", 1)[-1]
        return out
    except Exception:
        return {}


def _list_installed_snaps() -> set[str]:
    """Return lowercase installed Snap package names."""
    snaps: set[str] = set()
    snap_bin = Path("/snap/bin")
    if snap_bin.is_dir():
        try:
            for item in snap_bin.iterdir():
                snaps.add(item.name.lower())
        except Exception:
            pass
    if shutil.which("snap"):
        try:
            r = subprocess.run(["snap", "list"], capture_output=True, text=True, timeout=4)
            for line in r.stdout.splitlines()[1:]:
                cols = line.split()
                if cols:
                    snaps.add(cols[0].lower())
        except Exception:
            pass
    return snaps


def _scan_appimages() -> list[Path]:
    """Scan common Linux folders for AppImage files (Gear Lever, Downloads, Applications, /opt)."""
    roots = [
        Path.home() / "Applications",
        Path.home() / "AppImages",
        Path.home() / "Downloads",
        Path.home() / ".local/bin",
        Path.home() / "bin",
        Path("/opt"),
    ]
    found: list[Path] = []
    seen: set[str] = set()
    for r in roots:
        if not r.is_dir():
            continue
        try:
            for p in r.iterdir():
                if p.is_file() and p.name.lower().endswith(".appimage"):
                    rp = str(p.resolve())
                    if rp not in seen:
                        seen.add(rp)
                        found.append(p)
                elif p.is_dir() and not p.name.startswith("."):
                    try:
                        for sub in p.iterdir():
                            if sub.is_file() and sub.name.lower().endswith(".appimage"):
                                rp = str(sub.resolve())
                                if rp not in seen:
                                    seen.add(rp)
                                    found.append(sub)
                    except Exception:
                        continue
        except Exception:
            continue
    return found


def _which_extended(binary: str) -> str | None:
    """Check standard PATH plus ~/.local/bin, /usr/local/bin, and /snap/bin."""
    hit = shutil.which(binary)
    if hit:
        return hit
    for extra in (Path.home() / ".local/bin", Path("/usr/local/bin"), Path("/snap/bin")):
        cand = extra / binary
        if cand.is_file() and os.access(cand, os.X_OK):
            return str(cand)
    return None


def _scan_desktop_entries() -> list[dict[str, str]]:
    """Scan standard Linux .desktop files for all GUI apps installed on Ubuntu & Fedora."""
    dirs = [
        Path("/usr/share/applications"),
        Path("/usr/local/share/applications"),
        Path.home() / ".local/share/applications",
        Path("/var/lib/flatpak/exports/share/applications"),
        Path.home() / ".local/share/flatpak/exports/share/applications",
        Path("/var/lib/snapd/desktop/applications"),
    ]
    seen: set[str] = set()
    entries: list[dict[str, str]] = []
    for d in dirs:
        if not d.exists():
            continue
        for f in sorted(d.glob("*.desktop")):
            try:
                cp = configparser.ConfigParser(interpolation=None, strict=False)
                cp.read(f, encoding="utf-8")
                if "Desktop Entry" not in cp:
                    continue
                de = cp["Desktop Entry"]
                if de.get("NoDisplay", "").lower() == "true" or de.get("Hidden", "").lower() == "true":
                    continue
                if de.get("Type", "Application") != "Application":
                    continue
                name = (de.get("Name") or "").strip()
                exec_cmd = (de.get("Exec") or "").strip()
                if not name or not exec_cmd:
                    continue
                key = name.lower()
                if key in seen:
                    continue
                seen.add(key)
                entries.append({
                    "id": f.stem,
                    "name": name,
                    "exec": exec_cmd,
                    "categories": (de.get("Categories") or "").strip(),
                    "comment": (de.get("Comment") or "").strip()[:100],
                    "source": "flatpak" if "flatpak" in str(f) else ("snap" if "snapd" in str(f) else "desktop"),
                })
            except Exception:
                continue
    entries.sort(key=lambda x: x["name"].lower())
    return entries


def _match_flatpak_fuzzy(spec: dict[str, Any], flatpaks: dict[str, str]) -> str | None:
    """Match Flatpak by exact ID first, then case-insensitive ID/name tokens."""
    fp_lower = {k.lower(): k for k in flatpaks}
    for fp in spec.get("flatpaks") or []:
        if fp in flatpaks:
            return fp
        if fp.lower() in fp_lower:
            return fp_lower[fp.lower()]
    tokens = [t.lower() for t in (spec.get("match") or []) if len(t) >= 4]
    if not tokens:
        return None
    for fp_id, fp_name in flatpaks.items():
        blob = f"{fp_id} {fp_name}".lower()
        if any(tok in blob for tok in tokens):
            return fp_id
    return None


def _match_desktop_entry(spec: dict[str, Any], desktop_apps: list[dict[str, str]]) -> dict[str, str] | None:
    """Match any .desktop launcher (AppImageLauncher, Gear Lever, GitHub .deb/.rpm, Snap, Flatpak)."""
    tokens = [t.lower() for t in (spec.get("match") or []) if len(t) >= 4]
    if not tokens:
        return None
    for a in desktop_apps:
        blob = f"{a['name']} {a['id']} {a['exec']}".lower()
        if any(tok in blob for tok in tokens):
            return a
    return None


def _match_appimage(spec: dict[str, Any], appimages: list[Path]) -> Path | None:
    tokens = [t.lower().replace(" ", "") for t in (spec.get("match") or []) if len(t) >= 4]
    if not tokens:
        return None
    for p in appimages:
        norm = p.name.lower().replace(" ", "").replace("-", "").replace("_", "")
        if any(tok.replace("-", "").replace("_", "") in norm for tok in tokens):
            return p
    return None


def detect_all_apps(force_refresh: bool = False) -> dict[str, Any]:
    """Universal 7-layer Linux detector: Custom -> Flatpak -> Snap -> Native -> .desktop -> AppImage -> GSConnect."""
    now = time.monotonic()
    if not force_refresh and _APP_CACHE["data"] is not None and (now - _APP_CACHE["ts"]) < _CACHE_TTL_SEC:
        return _APP_CACHE["data"]

    flatpaks = _list_installed_flatpaks()
    snaps = _list_installed_snaps()
    desktop_apps = _scan_desktop_entries()
    appimages = _scan_appimages()
    overrides = get_app_overrides()

    # Merge any Flatpaks without a .desktop export into desktop_apps
    known_names = {a["name"].lower() for a in desktop_apps}
    for fp_id, fp_name in flatpaks.items():
        if fp_name.lower() not in known_names:
            desktop_apps.append({
                "id": fp_id,
                "name": fp_name,
                "exec": f"flatpak run {fp_id}",
                "categories": "Flatpak",
                "comment": fp_id,
                "source": "flatpak",
            })
    desktop_apps.sort(key=lambda x: x["name"].lower())

    curated_out: list[dict[str, Any]] = []
    for spec in CURATED_APPS:
        aid = spec["id"]
        custom_path = overrides.get(aid, "")
        installed = False
        mode = "none"
        launch_id = ""

        # Layer 1: Custom User Override
        if custom_path:
            installed, mode, launch_id = True, "custom", custom_path
        else:
            # Layer 2: Flatpak (exact or fuzzy)
            found_fp = _match_flatpak_fuzzy(spec, flatpaks)
            if found_fp:
                installed, mode, launch_id = True, "flatpak", found_fp
            # Layer 3: GSConnect special check for kdeconnect
            elif aid == "kdeconnect":
                gs_mode, gs_id = _detect_gsconnect()
                if gs_mode != "none":
                    installed, mode, launch_id = True, gs_mode, gs_id
            # Layer 4: Native binary on PATH / ~/.local/bin / /snap/bin
            if not installed:
                found_bin = next((_which_extended(b) for b in spec["bins"] if _which_extended(b)), None)
                if found_bin:
                    installed = True
                    mode = "snap" if "/snap/" in found_bin else "native"
                    launch_id = found_bin
            # Layer 5: Snap package name match
            if not installed and snaps:
                snap_hit = next((b for b in spec["bins"] if b.lower() in snaps), None)
                if snap_hit:
                    installed, mode, launch_id = True, "snap", snap_hit
            # Layer 6: Any .desktop launcher (Gear Lever, GitHub .deb/.rpm, Ubuntu Software, etc.)
            if not installed:
                de_hit = _match_desktop_entry(spec, desktop_apps)
                if de_hit:
                    installed = True
                    mode = de_hit["source"] if de_hit["source"] in ("flatpak", "snap") else "desktop"
                    launch_id = de_hit["exec"]
            # Layer 7: Standalone AppImage in ~/Applications, ~/Downloads, ~/AppImages, /opt
            if not installed:
                ai_hit = _match_appimage(spec, appimages)
                if ai_hit:
                    installed, mode, launch_id = True, "appimage", str(ai_hit)

        curated_out.append({
            "id": aid,
            "label": spec["label"],
            "category": spec["category"],
            "installed": installed,
            "mode": mode,
            "launch_id": launch_id,
            "custom_path": custom_path,
            "can_install": bool(spec["flatpaks"] or spec.get("pkg")),
            "install_hint": spec["flatpaks"][0] if spec["flatpaks"] else (spec.get("pkg") or ""),
        })

    data = {
        "curated": curated_out,
        "desktop_apps": desktop_apps,
        "installed_curated_count": sum(1 for a in curated_out if a["installed"]),
        "total_curated_count": len(curated_out),
        "total_desktop_count": len(desktop_apps),
    }
    _APP_CACHE["ts"] = now
    _APP_CACHE["data"] = data
    return data


def _is_curated_app_installed(spec: dict[str, Any]) -> bool:
    """Fast local check for whether a curated tool is already installed."""
    for b in spec.get("bins") or []:
        if shutil.which(b):
            return True
    fp_list = spec.get("flatpaks") or []
    if fp_list:
        installed_fps = _list_installed_flatpaks()
        for fp_id in fp_list:
            if fp_id in installed_fps:
                return True
    return False


def detect_missing_tools_for_prompt(prompt_text: str) -> list[dict[str, Any]]:
    """Detect tools required by a user prompt that are not currently installed (permission-gated)."""
    from . import job_manager
    return job_manager.detect_missing_tools_for_prompt(
        prompt_text,
        CURATED_APPS,
        _is_curated_app_installed,
    )


def install_curated_app(app_id: str) -> dict[str, Any]:
    """Install a curated app with live background progress tracking in the Notification Center."""
    from . import job_manager

    aid = (app_id or "").strip().lower()
    spec = next((s for s in CURATED_APPS if s["id"] == aid), None)
    if not spec:
        raise ValueError(f"Unknown app id: {app_id}")
    label = spec["label"]
    category = spec.get("category") or "Apps"
    method, cmd, cmd_hint = job_manager.resolve_install_command(spec)

    if cmd:
        def _on_done(_ok: bool) -> None:
            _APP_CACHE["data"] = None
            _APP_CACHE["ts"] = 0.0

        job = job_manager.start_command_job(
            app_id=aid,
            label=label,
            category=category,
            method=method,
            cmd=cmd,
            on_complete=_on_done,
        )
        _APP_CACHE["data"] = None
        return {
            "started": True,
            "method": method,
            "job_id": job.get("id"),
            "job": job,
            "message": f"Installing {label} via {method}. Watch live progress in the Notification Center.",
        }

    if shutil.which("gnome-software"):
        subprocess.Popen(["gnome-software", f"--search={label}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        job_manager.add_notification(f"Opened Software Center: {label}", f"Complete installation of {label} in GNOME Software, then click Rescan.", "info", "install")
        return {"started": True, "method": "gnome-software", "message": f"Opened Software Center searching for {label}."}

    if shutil.which("snap-store"):
        subprocess.Popen(["snap-store", f"--search={label}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        job_manager.add_notification(f"Opened App Center: {label}", f"Complete installation of {label} in Ubuntu App Center, then click Rescan.", "info", "install")
        return {"started": True, "method": "snap-store", "message": f"Opened Ubuntu App Center searching for {label}."}

    job_manager.add_notification(f"Manual install needed: {label}", f"Run: {cmd_hint}", "warning", "install")
    return {"started": False, "method": "manual", "command_hint": cmd_hint, "message": f"Run in terminal to install {label}: {cmd_hint}"}


# ---- Path Safety Helpers ----

def _resolve_in_home(raw_path: str) -> Path:
    home = Path.home().resolve()
    p = Path(raw_path).expanduser()
    if not p.is_absolute():
        p = home / p
    resolved = p.resolve()
    if resolved != home and home not in resolved.parents:
        raise ValueError(f"Path must be inside your home directory ({home}).")
    return resolved


def _resolve_in_workspace(raw_path: str) -> Path:
    p = Path(raw_path).expanduser()
    if not p.is_absolute():
        p = WORKSPACE_ROOTS[0] / p
    resolved = p.resolve()
    for root in WORKSPACE_ROOTS:
        rr = root.resolve()
        if resolved == rr or rr in resolved.parents:
            return resolved
    allowed = ", ".join(str(r) for r in WORKSPACE_ROOTS)
    raise ValueError(f"Write/Git/Build access is restricted to workspace folders: {allowed}")


def _clean_desktop_exec(exec_str: str, target: str = "") -> list[str]:
    """Strip freedesktop field codes (%u, %U, %f, %F, %i, %c, %k) and append target if provided."""
    tokens = shlex.split(exec_str)
    cleaned: list[str] = []
    inserted = False
    for tok in tokens:
        if tok in ("%u", "%U", "%f", "%F"):
            if target and not inserted:
                cleaned.append(target)
                inserted = True
            continue
        if tok.startswith("%") and len(tok) == 2:
            continue
        cleaned.append(tok)
    if target and not inserted:
        cleaned.append(target)
    return cleaned


# ---- Tool Implementations ----

def _tool_app_discover(args: dict[str, Any]) -> str:
    query = str(args.get("query", "")).strip().lower()
    info = detect_all_apps()
    lines: list[str] = []
    if not query:
        by_cat: dict[str, list[str]] = {}
        for a in info["curated"]:
            if a["installed"]:
                by_cat.setdefault(a["category"], []).append(f"{a['label']} ({a['mode']})")
        lines.append(f"Installed Workflow & Creative Tools ({info['installed_curated_count']} detected):")
        for cat, items in by_cat.items():
            lines.append(f"- {cat}: {', '.join(items)}")
        lines.append(f"\nTotal Fedora desktop apps discovered: {info['total_desktop_count']}.")
        sample = [a["name"] for a in info["desktop_apps"][:35]]
        if sample:
            lines.append("Sample desktop apps: " + ", ".join(sample))
        return "\n".join(lines)

    matches: list[str] = []
    for a in info["curated"]:
        if a["installed"] and (query in a["label"].lower() or query in a["id"].lower() or query in a["category"].lower()):
            matches.append(f"- {a['label']} [id={a['id']}, mode={a['mode']}, category={a['category']}]")
    for a in info["desktop_apps"]:
        blob = f"{a['name']} {a['id']} {a['categories']} {a['comment']}".lower()
        if query in blob:
            matches.append(f"- {a['name']} [id={a['id']}, {a['source']}] {a['comment']}")
    if not matches:
        return f"No installed apps matched '{query}'. Total installed desktop apps: {info['total_desktop_count']}."
    return f"Installed apps matching '{query}':\n" + "\n".join(matches[:30])


def launch_app_by_name(app_query: str, target: str = "") -> str:
    q = (app_query or "").strip()
    t = (target or "").strip()
    resolved_target = ""
    if t:
        if t.startswith(("http://", "https://")):
            resolved_target = t
        else:
            try:
                p = _resolve_in_home(t)
                if not p.exists():
                    return f"Target file not found: {p}"
                resolved_target = str(p)
            except ValueError as exc:
                return str(exc)

    if not q or q.lower() in ("default", "xdg-open", "open"):
        if not resolved_target:
            return "Provide a file path or URL when using app='default'."
        if not shutil.which("xdg-open"):
            return "xdg-open is not available on this system."
        subprocess.Popen(["xdg-open", resolved_target], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        return f"Opened {resolved_target} with default Fedora app."

    ql = q.lower()
    info = detect_all_apps()

    # 1. Check curated apps first
    for a in info["curated"]:
        if not a["installed"]:
            continue
        if ql in (a["id"].lower(), a["label"].lower()) or ql in a["label"].lower():
            if a["mode"] == "custom":
                raw = a["launch_id"].strip()
                if raw.startswith("flatpak run "):
                    cmd = shlex.split(raw) + ([resolved_target] if resolved_target else [])
                elif raw.endswith(".github.io") or "gnome-shell/extensions" in raw:
                    ext_id = Path(raw).name if "/" in raw else raw
                    if shutil.which("gapplication") and "gsconnect" in ext_id.lower():
                        cmd = ["gapplication", "launch", "org.gnome.Shell.Extensions.GSConnect"]
                    elif shutil.which("gnome-extensions"):
                        cmd = ["gnome-extensions", "prefs", ext_id]
                    else:
                        return f"Custom extension {ext_id} is registered for {a['label']}."
                elif raw.count(".") >= 2 and "/" not in raw and shutil.which("flatpak"):
                    cmd = ["flatpak", "run", raw] + ([resolved_target] if resolved_target else [])
                else:
                    expanded = str(Path(raw).expanduser())
                    exe = expanded if Path(expanded).exists() else (shutil.which(raw) or "")
                    if not exe:
                        return f"Custom path for {a['label']} not found: {raw}"
                    cmd = [exe] + ([resolved_target] if resolved_target else [])
            elif a["mode"] == "gsconnect":
                if shutil.which("gapplication"):
                    cmd = ["gapplication", "launch", "org.gnome.Shell.Extensions.GSConnect"]
                elif shutil.which("gnome-extensions"):
                    cmd = ["gnome-extensions", "prefs", "gsconnect@andyholmes.github.io"]
                else:
                    return "GSConnect GNOME Shell extension is installed and active."
            elif a["mode"] == "flatpak":
                if a["launch_id"].startswith("flatpak "):
                    cmd = _clean_desktop_exec(a["launch_id"], resolved_target)
                else:
                    cmd = ["flatpak", "run", a["launch_id"]] + ([resolved_target] if resolved_target else [])
            elif a["mode"] == "desktop":
                cmd = _clean_desktop_exec(a["launch_id"], resolved_target)
                if not cmd:
                    continue
            elif a["mode"] == "appimage":
                ai_path = Path(a["launch_id"])
                if not ai_path.exists():
                    continue
                try:
                    if not os.access(ai_path, os.X_OK):
                        os.chmod(ai_path, ai_path.stat().st_mode | 0o111)
                except Exception:
                    pass
                cmd = [str(ai_path)] + ([resolved_target] if resolved_target else [])
            else:
                bin_path = a["launch_id"] if Path(a["launch_id"]).is_file() else _which_extended(a["launch_id"])
                if not bin_path:
                    continue
                cmd = [bin_path] + ([resolved_target] if resolved_target else [])
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            return f"Launched {a['label']}" + (f" with {Path(resolved_target).name}" if resolved_target else "") + "."

    # 2. Check all discovered .desktop & Flatpak apps
    for a in info["desktop_apps"]:
        if ql == a["name"].lower() or ql == a["id"].lower() or ql in a["name"].lower() or ql in a["id"].lower():
            cmd = _clean_desktop_exec(a["exec"], resolved_target)
            if not cmd:
                continue
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            return f"Launched {a['name']}" + (f" with {Path(resolved_target).name}" if resolved_target else "") + "."

    # 3. Direct binary on PATH fallback (safe allow: no slashes)
    if "/" not in q and shutil.which(q):
        cmd = [shutil.which(q)] + ([resolved_target] if resolved_target else [])
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        return f"Launched {q}."

    return f"App '{app_query}' was not found among installed Fedora apps. Run app_discover to see available software."


def _tool_creative_image_edit(args: dict[str, Any]) -> str:
    action = str(args.get("action", "info")).strip().lower()
    try:
        in_p = _resolve_in_home(str(args.get("input_path", "")))
    except ValueError as exc:
        return str(exc)
    if not in_p.exists():
        return f"Input file not found: {in_p}"

    if action == "svg_export":
        inkscape = shutil.which("inkscape")
        fp_ink = "org.inkscape.Inkscape" in _list_installed_flatpaks()
        if not inkscape and not fp_ink:
            return "Inkscape is not installed (install via: sudo dnf install inkscape or Flatpak org.inkscape.Inkscape)."
        try:
            out_p = _resolve_in_home(str(args.get("output_path") or in_p.with_suffix(".png")))
        except ValueError as exc:
            return str(exc)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        base = [inkscape] if inkscape else ["flatpak", "run", "org.inkscape.Inkscape"]
        cmd = base + [str(in_p), f"--export-filename={out_p}"]
        if args.get("dpi"):
            cmd.append(f"--export-dpi={int(args['dpi'])}")
        if args.get("width"):
            cmd.append(f"--export-width={int(args['width'])}")
        if args.get("height"):
            cmd.append(f"--export-height={int(args['height'])}")
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        return f"Inkscape exit {r.returncode}. Saved: {out_p}\n{(r.stdout + r.stderr)[-1200:]}"

    magick = shutil.which("magick")
    convert = shutil.which("convert")
    identify = shutil.which("identify")
    if not magick and not convert:
        return "ImageMagick is not installed (install via: sudo dnf install ImageMagick)."

    if action == "info":
        cmd = [magick, "identify", "-verbose", str(in_p)] if magick else [identify or convert, str(in_p)]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        return (r.stdout or r.stderr)[:2500]

    try:
        out_p = _resolve_in_home(str(args.get("output_path") or ""))
    except ValueError as exc:
        return str(exc)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    cmd = [magick, str(in_p)] if magick else [convert, str(in_p)]
    if action == "resize":
        w = args.get("width") or ""
        h = args.get("height") or ""
        if not w and not h:
            return "Provide width and/or height for resize."
        cmd += ["-resize", f"{w}x{h}"]
    elif action == "set_dpi":
        dpi = int(args.get("dpi") or 300)
        cmd += ["-units", "PixelsPerInch", "-density", str(dpi)]
    elif action != "convert":
        return f"Unsupported image action: {action}"
    cmd.append(str(out_p))
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        return f"ImageMagick error ({r.returncode}): {r.stderr[-1000:]}"
    return f"Saved {out_p} ({out_p.stat().st_size:,} B)."


def _tool_creative_media_ffmpeg(args: dict[str, Any]) -> str:
    action = str(args.get("action", "probe")).strip().lower()
    try:
        in_p = _resolve_in_home(str(args.get("input_path", "")))
    except ValueError as exc:
        return str(exc)
    if not in_p.exists():
        return f"Input media file not found: {in_p}"

    if action == "probe":
        ffprobe = shutil.which("ffprobe")
        if not ffprobe:
            return "ffprobe/ffmpeg is not installed (install via: sudo dnf install ffmpeg)."
        r = subprocess.run(
            [ffprobe, "-v", "error", "-show_format", "-show_streams", str(in_p)],
            capture_output=True, text=True, timeout=20,
        )
        return (r.stdout or r.stderr)[:3000]

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return "FFmpeg is not installed (install via: sudo dnf install ffmpeg)."
    try:
        out_p = _resolve_in_home(str(args.get("output_path") or ""))
    except ValueError as exc:
        return str(exc)
    out_p.parent.mkdir(parents=True, exist_ok=True)

    cmd = [ffmpeg, "-y"]
    if args.get("start"):
        cmd += ["-ss", str(args["start"])]
    cmd += ["-i", str(in_p)]
    if action == "trim":
        if args.get("duration"):
            cmd += ["-t", str(args["duration"])]
        cmd += ["-c", "copy", str(out_p)]
    elif action == "extract_audio":
        cmd += ["-vn", "-q:a", "2", str(out_p)]
    elif action == "thumbnail":
        cmd += ["-frames:v", "1", str(out_p)]
    elif action == "compress":
        cmd += ["-c:v", "libx264", "-crf", "24", "-preset", "veryfast", "-c:a", "aac", "-b:a", "128k", str(out_p)]
    else:
        return f"Unsupported FFmpeg action: {action}"

    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if r.returncode != 0:
        return f"FFmpeg error ({r.returncode}): {r.stderr[-1200:]}"
    return f"FFmpeg {action} complete -> {out_p} ({out_p.stat().st_size:,} B)."


def _tool_creative_gimp_batch(args: dict[str, Any]) -> str:
    app = str(args.get("app", "gimp")).strip().lower()
    batch = str(args.get("gimp_batch", "")).strip()
    fpath = str(args.get("file_path", "")).strip()
    if app == "gimp" and batch:
        gimp_bin = shutil.which("gimp")
        if not gimp_bin:
            return "GIMP CLI is not installed natively."
        cmd = [gimp_bin, "-i", "-b", batch, "-b", "(gimp-quit 0)"]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        return f"GIMP batch exit {r.returncode}\n{(r.stdout + r.stderr)[-1500:]}"
    return launch_app_by_name(app, fpath)


def _tool_workspace_files(args: dict[str, Any]) -> str:
    action = str(args.get("action", "list")).strip().lower()
    raw_path = str(args.get("path", "")).strip()
    if not raw_path and action == "write":
        return (
            "Error: workspace_files write requires an explicit file 'path'. "
            "Your tool call appears truncated or missing 'path'. "
            "Retry with 'path' placed BEFORE 'content' and split large files into smaller chunks."
        )
    raw_path = raw_path or str(WORKSPACE_ROOTS[0])
    try:
        target = _resolve_in_workspace(raw_path)
    except ValueError as exc:
        return str(exc)

    if action == "list":
        if not target.exists():
            return f"Directory does not exist yet: {target}"
        if target.is_file():
            return f"File: {target} ({target.stat().st_size:,} B)"
        items = []
        for child in sorted(target.iterdir())[:80]:
            tag = "/" if child.is_dir() else f" ({child.stat().st_size:,} B)"
            items.append(f"- {child.name}{tag}")
        return f"Contents of {target}:\n" + ("\n".join(items) or "(empty)")

    if action == "find":
        pat = str(args.get("pattern") or "*").strip()
        if not target.exists():
            return f"Directory not found: {target}"
        found = [str(p.relative_to(target)) for p in target.rglob(pat) if ".git" not in p.parts][:60]
        return f"Matches for '{pat}' in {target}:\n" + ("\n".join(f"- {x}" for x in found) or "No matches.")

    if action == "write":
        raw_write_path = str(args.get("path", "")).strip()
        if not raw_write_path:
            return (
                "Error: workspace_files write requires an explicit file 'path'. "
                "Retry with 'path' FIRST before 'content'."
            )
        if (
            target.resolve() in {r.resolve() for r in WORKSPACE_ROOTS}
            or raw_write_path.endswith(("/", "\\"))
            or (target.exists() and target.is_dir())
        ):
            return (
                f"Error: Cannot write because '{target}' is a directory, not a file. "
                "Provide a file path including the filename and extension (for example: "
                "'Gemma_Companion/app/build.gradle.kts')."
            )
        content = str(args.get("content", ""))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return f"Wrote {len(content):,} chars to {target}."

    return f"Unknown workspace_files action: {action}"


def _tool_dev_git(args: dict[str, Any]) -> str:
    if not shutil.which("git"):
        return "Git is not installed."
    try:
        repo = _resolve_in_workspace(str(args.get("repo_path", "")))
    except ValueError as exc:
        return str(exc)
    if not (repo / ".git").exists():
        return f"Not a Git repository: {repo}"

    action = str(args.get("action", "status")).strip().lower()
    if action == "status":
        cmd = ["git", "-C", str(repo), "status", "-sb"]
    elif action == "diff":
        cmd = ["git", "-C", str(repo), "diff", "--stat"]
    elif action == "log":
        cmd = ["git", "-C", str(repo), "log", "-n", "12", "--oneline"]
    elif action == "branch":
        cmd = ["git", "-C", str(repo), "branch", "-vv"]
    elif action == "commit":
        msg = str(args.get("message", "")).strip()
        if not msg:
            return "A commit message is required."
        subprocess.run(["git", "-C", str(repo), "add", "-u"], capture_output=True, text=True, timeout=20)
        cmd = ["git", "-C", str(repo), "commit", "-m", msg]
    else:
        return f"Unsupported git action: {action}"

    r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    return (r.stdout + r.stderr)[:3000] or "(no output)"


def _tool_dev_android_adb(args: dict[str, Any]) -> str:
    action = str(args.get("action", "devices")).strip().lower()
    if action == "gradle_build":
        try:
            proj = _resolve_in_workspace(str(args.get("path", "")))
        except ValueError as exc:
            return str(exc)
        gradlew = proj / "gradlew"
        if not gradlew.exists():
            return f"No gradlew wrapper found in {proj}."
        task = re.sub(r"[^a-zA-Z0-9:_-]+", "", str(args.get("gradle_task") or "assembleDebug"))
        r = subprocess.run([str(gradlew), task], cwd=str(proj), capture_output=True, text=True, timeout=300)
        return f"Gradle {task} exit {r.returncode}:\n{(r.stdout + r.stderr)[-2500:]}"

    adb = shutil.which("adb")
    if not adb:
        return "ADB is not installed (install android-tools on Fedora)."

    if action == "devices":
        r = subprocess.run([adb, "devices", "-l"], capture_output=True, text=True, timeout=15)
        return (r.stdout + r.stderr).strip()
    if action == "logcat":
        r = subprocess.run([adb, "logcat", "-d", "-t", "80"], capture_output=True, text=True, timeout=15)
        return (r.stdout or r.stderr)[-3500:]
    if action == "install_apk":
        try:
            apk = _resolve_in_home(str(args.get("path", "")))
        except ValueError as exc:
            return str(exc)
        r = subprocess.run([adb, "install", "-r", str(apk)], capture_output=True, text=True, timeout=90)
        return (r.stdout + r.stderr).strip()
    if action == "screencap":
        out_dir = WORKSPACE_ROOTS[0] / "ADB_Captures"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_file = out_dir / f"screen_{int(time.time())}.png"
        r = subprocess.run([adb, "exec-out", "screencap", "-p"], capture_output=True, timeout=20)
        if r.returncode != 0 or not r.stdout:
            return f"ADB screencap failed: {r.stderr.decode(errors='replace')}"
        out_file.write_bytes(r.stdout)
        return f"Saved Android screenshot to {out_file} ({len(r.stdout):,} B)."
    if action in ("push", "pull"):
        try:
            local = _resolve_in_home(str(args.get("path", "")))
        except ValueError as exc:
            return str(exc)
        remote = str(args.get("remote_path", "")).strip()
        if not remote:
            return "remote_path is required for push/pull."
        cmd = [adb, "push", str(local), remote] if action == "push" else [adb, "pull", remote, str(local)]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        return (r.stdout + r.stderr).strip()

    return f"Unsupported ADB action: {action}"


def _tool_dev_run_script(args: dict[str, Any]) -> str:
    lang = str(args.get("language", "python")).strip().lower()
    code = str(args.get("code", ""))
    if not code.strip():
        return "Script code is empty."
    out_dir = WORKSPACE_ROOTS[0] / "Gemma_Scripts"
    out_dir.mkdir(parents=True, exist_ok=True)
    ext = ".sh" if lang in ("bash", "sh") else ".py"
    raw_name = str(args.get("filename") or f"run_{int(time.time())}{ext}")
    safe_name = re.sub(r"[^a-zA-Z0-9_.-]+", "_", raw_name)
    if not safe_name.endswith(ext):
        safe_name += ext
    script_path = out_dir / safe_name
    script_path.write_text(code, encoding="utf-8")

    cmd = ["bash", str(script_path)] if ext == ".sh" else ["python3", str(script_path)]
    try:
        r = subprocess.run(cmd, cwd=str(out_dir), capture_output=True, text=True, timeout=60)
        return f"Script: {script_path}\nExit code: {r.returncode}\nSTDOUT:\n{r.stdout[-2500:]}\nSTDERR:\n{r.stderr[-1200:]}"
    except subprocess.TimeoutExpired:
        return f"Script {script_path.name} timed out after 60s."


def _tool_office_pdf_extract(args: dict[str, Any]) -> str:
    action = str(args.get("action", "extract_text")).strip().lower()
    try:
        fp = _resolve_in_home(str(args.get("file_path", "")))
    except ValueError as exc:
        return str(exc)
    if not fp.exists():
        return f"File not found: {fp}"

    if action == "open_okular":
        return launch_app_by_name("okular", str(fp))
    if action == "open_onlyoffice":
        return launch_app_by_name("onlyoffice", str(fp))
    if action == "convert_to_pdf":
        lo = shutil.which("libreoffice") or shutil.which("soffice")
        if not lo:
            return "LibreOffice is not installed for headless conversion (you can open it in ONLYOFFICE instead)."
        r = subprocess.run([lo, "--headless", "--convert-to", "pdf", "--outdir", str(fp.parent), str(fp)], capture_output=True, text=True, timeout=60)
        return f"Exit {r.returncode}: {(r.stdout + r.stderr).strip()}"
    if action == "pdf_info":
        pdfinfo = shutil.which("pdfinfo")
        if pdfinfo:
            r = subprocess.run([pdfinfo, str(fp)], capture_output=True, text=True, timeout=15)
            return (r.stdout or r.stderr)[:2000]
        return f"File: {fp.name}, size: {fp.stat().st_size:,} B (install poppler-utils for pdfinfo)."
    if action == "extract_text":
        max_pages = max(1, min(30, int(args.get("max_pages") or 10)))
        pdftotext = shutil.which("pdftotext")
        if pdftotext:
            r = subprocess.run([pdftotext, "-f", "1", "-l", str(max_pages), str(fp), "-"], capture_output=True, text=True, timeout=20)
            txt = r.stdout.strip()
            return (txt[:8000] + "\n... [truncated]") if len(txt) > 8000 else (txt or "No selectable text found in PDF.")
        try:
            from pypdf import PdfReader  # type: ignore
            reader = PdfReader(str(fp))
            chunks = [(p.extract_text() or "") for p in reader.pages[:max_pages]]
            txt = "\n\n".join(chunks).strip()
            return (txt[:8000] + "\n... [truncated]") if len(txt) > 8000 else (txt or "No selectable text found.")
        except Exception:
            return "Install poppler-utils (`sudo dnf install poppler-utils`) for PDF text extraction."
    return f"Unknown office/PDF action: {action}"


def _tool_desktop_clipboard(args: dict[str, Any]) -> str:
    action = str(args.get("action", "read")).strip().lower()
    if action == "write":
        wl_copy = shutil.which("wl-copy")
        if not wl_copy:
            return "wl-copy is not installed (install wl-clipboard)."
        text = str(args.get("text", ""))
        subprocess.run([wl_copy], input=text, text=True, timeout=5)
        return f"Copied {len(text):,} characters to Fedora Wayland clipboard."
    wl_paste = shutil.which("wl-paste")
    if not wl_paste:
        return "wl-paste is not installed (install wl-clipboard)."
    r = subprocess.run([wl_paste, "--no-newline"], capture_output=True, text=True, timeout=5)
    return (r.stdout[:6000] or "(clipboard empty)")


def _tool_net_devices_sync(args: dict[str, Any]) -> str:
    action = str(args.get("action", "tailscale_status")).strip().lower()
    if action == "tailscale_status":
        ts = shutil.which("tailscale")
        if not ts:
            return "Tailscale CLI is not installed."
        r = subprocess.run([ts, "status"], capture_output=True, text=True, timeout=10)
        return (r.stdout or r.stderr)[:3000]
    if action == "syncthing_status":
        r = subprocess.run(["systemctl", "--user", "is-active", "syncthing.service"], capture_output=True, text=True, timeout=5)
        ws = WORKSPACE_ROOTS[0]
        ws_count = sum(1 for _ in ws.iterdir()) if ws.exists() else 0
        return f"syncthing.service (user): {(r.stdout or r.stderr).strip()}\n~/Workspace items: {ws_count}"
    if action.startswith("kdeconnect"):
        kc = shutil.which("kdeconnect-cli")
        if not kc:
            gs_mode, gs_id = _detect_gsconnect()
            if gs_mode == "gsconnect":
                return f"GSConnect ({gs_id}) is installed and managed via GNOME Shell. Use the GNOME top-bar menu or open GSConnect settings to pair/share with your phone."
            return "Neither GSConnect nor kdeconnect-cli is installed."
        if action == "kdeconnect_list":
            r = subprocess.run([kc, "-a"], capture_output=True, text=True, timeout=10)
            return (r.stdout or r.stderr).strip() or "No paired/reachable KDE Connect devices."
        dev = str(args.get("device_id", "")).strip()
        if not dev:
            return "device_id is required."
        if action == "kdeconnect_ping":
            r = subprocess.run([kc, "-d", dev, "--ping-msg", str(args.get("file_or_text") or "Ping from Gemma Studio")], capture_output=True, text=True, timeout=10)
            return (r.stdout or r.stderr).strip() or f"Pinged {dev}."
        if action == "kdeconnect_share":
            payload = str(args.get("file_or_text", "")).strip()
            r = subprocess.run([kc, "-d", dev, "--share", payload], capture_output=True, text=True, timeout=15)
            return (r.stdout or r.stderr).strip() or f"Shared to {dev}."
    return f"Unknown net_devices_sync action: {action}"


def _tool_bench_diagnostics(args: dict[str, Any]) -> str:
    check = str(args.get("check", "all")).strip().lower()
    parts: list[str] = []
    if check in ("thermals", "all"):
        if shutil.which("sensors"):
            r = subprocess.run(["sensors"], capture_output=True, text=True, timeout=10)
            parts.append("=== Thermals (sensors) ===\n" + (r.stdout or r.stderr)[:1500])
        else:
            temps = []
            for tz in sorted(Path("/sys/class/thermal").glob("thermal_zone*/temp")):
                try:
                    t = int(tz.read_text().strip()) / 1000.0
                    temps.append(f"{tz.parent.name}: {t:.1f}°C")
                except Exception:
                    pass
            parts.append("=== Thermals ===\n" + (", ".join(temps) or "Unavailable"))
    if check in ("ssd_health", "all"):
        if shutil.which("smartctl"):
            r = subprocess.run(["smartctl", "-H", "/dev/sda"], capture_output=True, text=True, timeout=10)
            parts.append("=== SSD SMART ===\n" + (r.stdout or r.stderr)[-800:])
        else:
            parts.append("=== SSD SMART ===\nsmartctl not installed.")
    if check in ("brightness", "all"):
        if shutil.which("brightnessctl"):
            r = subprocess.run(["brightnessctl", "info"], capture_output=True, text=True, timeout=5)
            parts.append("=== Brightness ===\n" + (r.stdout or r.stderr).strip())
    if check in ("network", "all"):
        if shutil.which("ip"):
            r = subprocess.run(["ip", "-brief", "addr"], capture_output=True, text=True, timeout=5)
            parts.append("=== Network ===\n" + (r.stdout or r.stderr).strip())
    return "\n\n".join(parts) or "No diagnostic checks matched."


def execute_desktop_tool(name: str, args: dict[str, Any]) -> str:
    if name == "app_discover":
        return _tool_app_discover(args)
    if name == "app_launch":
        return launch_app_by_name(str(args.get("app", "")), str(args.get("target", "")))
    if name == "creative_image_edit":
        return _tool_creative_image_edit(args)
    if name == "creative_media_ffmpeg":
        return _tool_creative_media_ffmpeg(args)
    if name == "creative_gimp_batch":
        return _tool_creative_gimp_batch(args)
    if name == "workspace_files":
        return _tool_workspace_files(args)
    if name == "dev_git":
        return _tool_dev_git(args)
    if name == "dev_android_adb":
        return _tool_dev_android_adb(args)
    if name == "dev_run_script":
        return _tool_dev_run_script(args)
    if name == "office_pdf_extract":
        return _tool_office_pdf_extract(args)
    if name == "desktop_clipboard":
        return _tool_desktop_clipboard(args)
    if name == "net_devices_sync":
        return _tool_net_devices_sync(args)
    if name == "bench_diagnostics":
        return _tool_bench_diagnostics(args)
    return f"Unknown desktop/creative tool: {name}"
