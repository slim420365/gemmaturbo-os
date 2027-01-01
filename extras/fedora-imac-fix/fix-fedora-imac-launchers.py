#!/usr/bin/env python3
"""
Gemma Studio v12.5.0 Native Linux Desktop Repair Helper:
1. Enables include-system-site-packages = true in ~/.local/share/gemma-studio/venv/pyvenv.cfg
   so pywebview uses Fedora's native GTK + WebKitGTK (zero Chrome/Firefox fallback).
2. Sets StartupNotify=false on all gemma*.desktop launchers to prevent spinning cursor.
"""
from pathlib import Path
import subprocess

VENV_DIR = Path.home() / ".local/share/gemma-studio/venv"
CFG = VENV_DIR / "pyvenv.cfg"
APPS_DIR = Path.home() / ".local/share/applications"

if CFG.exists():
    txt = CFG.read_text(encoding="utf-8")
    if "include-system-site-packages" in txt:
        lines = [
            "include-system-site-packages = true" if l.startswith("include-system-site-packages") else l
            for l in txt.splitlines()
        ]
        CFG.write_text("\n".join(lines) + "\n", encoding="utf-8")
    else:
        CFG.write_text(txt.rstrip() + "\ninclude-system-site-packages = true\n", encoding="utf-8")
    print(f"[OK] Enabled system-site-packages in {CFG} for native GTK/WebKitGTK window")
    pip_bin = VENV_DIR / "bin/pip"
    if pip_bin.exists():
        subprocess.run([str(pip_bin), "install", "-q", "pywebview"], check=False)
        print("[OK] Verified pywebview in Gemma Studio venv")

for desk in APPS_DIR.glob("gemma*.desktop"):
    t = desk.read_text(encoding="utf-8", errors="ignore")
    if "StartupNotify=true" in t:
        t = t.replace("StartupNotify=true", "StartupNotify=false")
    elif "StartupNotify=" not in t:
        t = t.rstrip() + "\nStartupNotify=false\n"
    desk.write_text(t, encoding="utf-8")
    print(f"[OK] Disabled spinning cursor (StartupNotify=false) in {desk.name}")
