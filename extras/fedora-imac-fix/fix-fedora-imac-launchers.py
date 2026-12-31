#!/usr/bin/env python3
"""
One-shot hotfix for Fedora iMac (~/.local/share/gemma-studio/app):
1. Detects Flatpak com.google.Chrome / org.chromium.Chromium for standalone --app= windows
   instead of falling back to Firefox tabs.
2. Prevents finally: _perform_full_shutdown() from killing the in-process :8420 backend
   when launching an external browser window.
3. Fixes Gemma Studio Updater desktop launcher spinning cursor (StartupNotify=false).
"""
from pathlib import Path

APP_DIR = Path.home() / ".local/share/gemma-studio/app"
STUDIO_PY = APP_DIR / "gemma_studio_app.py"
APPS_DIR = Path.home() / ".local/share/applications"

if STUDIO_PY.exists():
    txt = STUDIO_PY.read_text(encoding="utf-8")
    marker = "webbrowser.open(url)"
    patch = (
        "flatpak_cmd = None\n"
        "            for _fid in ('com.google.Chrome', 'org.chromium.Chromium', 'com.brave.Browser'):\n"
        "                if shutil.which('flatpak') and subprocess.run(['flatpak', 'info', _fid], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:\n"
        "                    flatpak_cmd = ['flatpak', 'run', _fid, f'--app={url}', '--new-window']\n"
        "                    break\n"
        "            if flatpak_cmd:\n"
        "                proc = subprocess.Popen(flatpak_cmd)\n"
        "                proc.wait()\n"
        "            else:\n"
        "                webbrowser.open(url)\n"
        "                while True:\n"
        "                    time.sleep(2)"
    )
    if "com.google.Chrome" not in txt and marker in txt:
        txt = txt.replace(marker, patch, 1)
        STUDIO_PY.write_text(txt, encoding="utf-8")
        print(f"[OK] Patched {STUDIO_PY} for Flatpak Chrome --app= standalone window")
    else:
        print(f"[SKIP] {STUDIO_PY} already patched or marker not found")
else:
    print(f"[WARN] Not found: {STUDIO_PY}")

for desk in APPS_DIR.glob("gemma*.desktop"):
    t = desk.read_text(encoding="utf-8", errors="ignore")
    if "StartupNotify=true" in t:
        t = t.replace("StartupNotify=true", "StartupNotify=false")
    elif "StartupNotify=" not in t:
        t = t.rstrip() + "\nStartupNotify=false\n"
    desk.write_text(t, encoding="utf-8")
    print(f"[OK] Disabled spinning cursor (StartupNotify=false) in {desk.name}")
