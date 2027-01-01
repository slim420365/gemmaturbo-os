#!/usr/bin/env python3
"""Gemma Studio Updater v10.5.2 — Fullscreen Game Mode & Desktop Visual Launcher.

Uses the same OS-neutral Game Mode / Touch Kiosk detection and HiDPI auto-zoom
as gemma_studio_app.py so the updater fills the entire screen cleanly on handhelds
and renders as a crisp themed Obsidian card window on desktop.
"""
from __future__ import annotations

import os
import sys
import webbrowser
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

PORT = int(os.environ.get("GEMMA_STUDIO_PORT", "8420"))
URL = f"http://127.0.0.1:{PORT}/updater"


def main() -> int:

    try:
        import subprocess as _sp
        _art_py = Path(__file__).resolve().parent / 'steam_art_installer.py'
        if _art_py.is_file():
            _sp.Popen([sys.executable, str(_art_py)], stdout=_sp.DEVNULL, stderr=_sp.DEVNULL)
    except Exception:
        pass
    try:
        import gemma_studio_app as gsa  # type: ignore
        if not gsa._ensure_backend_running():
            webbrowser.open(str(APP_DIR / "frontend" / "updater.html"))
            return 0
        kiosk = gsa._detect_game_or_touch_mode()
        zoom = gsa._compute_handheld_zoom()
        import webview  # type: ignore
        win = webview.create_window(
            title="Gemma Studio Updater",
            url=f"{URL}?kiosk=1&touch=1" if kiosk else URL,
            width=1080,
            height=720,
            min_size=(480, 360) if kiosk else (720, 520),
            maximized=not kiosk,
            fullscreen=kiosk,
            frameless=kiosk,
            background_color="#0c0f16",
            text_select=True,
        )
        def _cfg(_w):
            try:
                from gi.repository import GLib, Gtk  # type: ignore
                for top in Gtk.Window.list_toplevels():
                    if kiosk:
                        if hasattr(top, "set_decorated"): top.set_decorated(False)
                        if hasattr(top, "fullscreen"): top.fullscreen()
                    views = []
                    gsa._find_webkit_views(top, views)
                    for wv in views:
                        if zoom != 1.0 and hasattr(wv, "set_zoom_level"):
                            wv.set_zoom_level(zoom)
            except Exception:
                pass
        webview.start(func=_cfg, args=(win,), gui="gtk", private_mode=False)
        return 0
    except Exception:
        webbrowser.open(URL)
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
