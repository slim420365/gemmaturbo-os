#!/usr/bin/env python3
"""Gemma Studio v8.8.0 — Native Linux Desktop Application Shell (WebKitGTK / PyWebView).

Features:
- Sets GLib prgname/app_id ('gemma-studio'), application name ('Gemma Studio'), and GTK default icon
  BEFORE WebView/GTK initializes so GNOME Dash-to-Dock & Alt-Tab show the real Gemma Studio icon & name.
- Attaches a native GTK3 HeaderBar dynamically styled with the active Gemma Studio theme palette
  (from ~/.local/share/gemma-studio/theme_prefs.json) and live-updates whenever you switch themes or Light/Dark mode.
- Grants local microphone/media permissions inside WebKitGTK so voice dictation works seamlessly.
- Connects to the background gemma-studio systemd service, OR auto-starts FastAPI in-process.
- Engages temporary System Turbo Boost on open and performs full teardown/exit on window close (X button).
"""
from __future__ import annotations

import atexit
import os
import signal
import sys
import threading
import time
import urllib.request
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

try:
    import gemma_studio_theme as theme_mod  # noqa: E402
except Exception:
    theme_mod = None

# Set uniform process identity BEFORE GTK / PyWebView reads sys.argv[0]
sys.argv[0] = "gemma-studio"

PORT = int(os.environ.get("GEMMA_STUDIO_PORT", "8420"))
URL = f"http://127.0.0.1:{PORT}"
ICON_PNG = APP_DIR / "assets" / "gemma-studio.png"


def _load_palette() -> dict[str, str]:
    if theme_mod is not None:
        try:
            return theme_mod.get_tk_palette()
        except Exception:
            pass
    return {
        "theme": "obsidian",
        "mode": "dark",
        "label": "Obsidian · Dark",
        "bg": "#0d1017",
        "surface": "#151924",
        "surface_2": "#1d2333",
        "border": "#2b3348",
        "fg": "#e8ecf5",
        "muted": "#96a1b8",
        "accent": "#38bdf8",
        "accent_fg": "#08121c",
        "accent_hover": "#0ea5e9",
    }


def _build_gtk_header_css(pal: dict[str, str]) -> bytes:
    bg = pal["bg"]
    surf = pal["surface"]
    surf2 = pal["surface_2"]
    brd = pal["border"]
    fg = pal["fg"]
    muted = pal["muted"]
    acc = pal["accent"]
    css = f"""
    window, window.background {{
        background-color: {bg};
        color: {fg};
    }}
    headerbar.gemma-themed-hb,
    headerbar.gemma-themed-hb:backdrop {{
        background-color: {surf};
        background-image: none;
        color: {fg};
        border-bottom: 1px solid {brd};
        border-top: 2px solid {acc};
        box-shadow: none;
        min-height: 36px;
        padding: 0 8px;
    }}
    headerbar.gemma-themed-hb .title {{
        color: {fg};
        font-weight: 700;
        font-size: 13px;
    }}
    headerbar.gemma-themed-hb .subtitle {{
        color: {muted};
        font-size: 11px;
    }}
    headerbar.gemma-themed-hb button.titlebutton {{
        color: {fg};
        background-color: {surf2};
        background-image: none;
        border: 1px solid {brd};
        border-radius: 999px;
        min-width: 24px;
        min-height: 24px;
        margin: 0 2px;
        padding: 0;
        box-shadow: none;
    }}
    headerbar.gemma-themed-hb button.titlebutton:hover {{
        background-color: {acc};
        color: {pal.get("accent_fg", "#ffffff")};
        border-color: {acc};
    }}
    """
    return css.encode("utf-8")


def _init_gtk_identity() -> None:
    """Register Wayland app_id, GNOME application name, dark preference, and default icon before Gtk.init."""
    try:
        import gi  # type: ignore

        try:
            gi.require_version("Gtk", "3.0")
        except Exception:
            pass
        from gi.repository import GLib, Gtk  # type: ignore

        GLib.set_prgname("gemma-studio")
        GLib.set_application_name("Gemma Studio")
        Gtk.Window.set_default_icon_name("gemma-studio")
        if ICON_PNG.is_file():
            try:
                Gtk.Window.set_default_icon_from_file(str(ICON_PNG))
            except Exception:
                pass
        pal = _load_palette()
        settings = Gtk.Settings.get_default()
        if settings is not None:
            settings.set_property("gtk-application-prefer-dark-theme", pal.get("mode", "dark") == "dark")
    except Exception:
        pass


def _find_webkit_views(widget, out: list) -> None:
    """Recursively locate WebKitWebView instances inside a GTK container tree."""
    tname = type(widget).__name__
    if "WebView" in tname:
        out.append(widget)
    if hasattr(widget, "get_children"):
        try:
            for child in widget.get_children():
                _find_webkit_views(child, out)
        except Exception:
            pass
    elif hasattr(widget, "get_first_child"):
        try:
            child = widget.get_first_child()
            while child is not None:
                _find_webkit_views(child, out)
                child = child.get_next_sibling()
        except Exception:
            pass


def _on_permission_request(webview_widget, request) -> bool:
    """Auto-allow local microphone & media-stream requests from 127.0.0.1 / localhost."""
    try:
        uri = str(webview_widget.get_uri() or "")
        if uri.startswith(("http://127.0.0.1", "http://localhost")):
            request.allow()
            return True
    except Exception:
        try:
            request.allow()
            return True
        except Exception:
            pass
    return False


_GTK_THEME_SYNC_HOOKS: dict[str, object] = {}


class _WindowBridge:
    """Zero-polling JS-to-GTK bridge: repaints the native titlebar only when the user changes themes."""

    def sync_theme(self) -> bool:
        fn = _GTK_THEME_SYNC_HOOKS.get("apply")
        if callable(fn):
            try:
                fn()
                return True
            except Exception:
                pass
        return False




def _detect_game_or_touch_mode() -> bool:
    """Detect Game Mode / Gamescope / compact touch kiosk strictly via OS-neutral signals."""
    env_flag = (os.environ.get("GEMMA_KIOSK") or os.environ.get("GEMMA_TOUCH_MODE") or "").strip().lower()
    if env_flag in ("0", "false", "no", "off", "desktop"):
        return False
    if env_flag in ("1", "true", "yes", "on", "kiosk", "touch"):
        return True
    if any(arg in sys.argv[1:] for arg in ("--kiosk", "--touch", "--fullscreen")):
        return True
    # Steam Game Mode / Gamescope compositor signals
    if any(os.environ.get(k) for k in ("GAMESCOPE_WAYLAND_DISPLAY", "SteamGamepadUI", "STEAM_GAMEPADUI", "STEAM_TENFOOT")):
        return True
    xdg = (os.environ.get("XDG_CURRENT_DESKTOP") or os.environ.get("DESKTOP_SESSION") or "").lower()
    if "gamescope" in xdg or "steamos" in xdg:
        return True
    # Compact physical screen (< 260 mm diagonal) with touch input
    try:
        import gi  # type: ignore
        gi.require_version("Gdk", "3.0")
        from gi.repository import Gdk  # type: ignore
        display = Gdk.Display.get_default()
        if display is not None:
            mon = display.get_primary_monitor() or display.get_monitor(0)
            if mon is not None:
                w_mm = int(mon.get_width_mm() or 0)
                h_mm = int(mon.get_height_mm() or 0)
                if w_mm > 0 and h_mm > 0 and (w_mm * w_mm + h_mm * h_mm) ** 0.5 < 260.0:
                    seat = display.get_default_seat()
                    slaves = seat.get_slaves(Gdk.SeatCapabilities.TOUCH) if seat is not None else []
                    if slaves:
                        return True
    except Exception:
        pass
    return False


def _compute_handheld_zoom() -> float:
    """Compute crisp auto-zoom factor for Game Mode / compact HiDPI touch screens (1.0 on desktop)."""
    override = (os.environ.get("GEMMA_UI_ZOOM") or "").strip()
    if override:
        try:
            return max(0.75, min(2.5, float(override)))
        except ValueError:
            pass
    if not _detect_game_or_touch_mode():
        return 1.0
    try:
        import gi  # type: ignore
        gi.require_version("Gdk", "3.0")
        from gi.repository import Gdk  # type: ignore
        display = Gdk.Display.get_default()
        if display is not None:
            mon = display.get_primary_monitor() or display.get_monitor(0)
            if mon is not None:
                geo = mon.get_geometry()
                w = int(geo.width or 0)
                if w >= 2400:
                    return 1.75
                if w >= 1900:
                    return 1.40
                if w >= 1200:
                    return 1.15
    except Exception:
        pass
    return 1.25


def _safe_initial_window_size() -> tuple[int, int]:
    """Return initial window (width, height) clamped safely inside the primary monitor."""
    try:
        import gi  # type: ignore
        gi.require_version("Gdk", "3.0")
        from gi.repository import Gdk  # type: ignore
        display = Gdk.Display.get_default()
        if display is not None:
            mon = display.get_primary_monitor() or display.get_monitor(0)
            if mon is not None:
                wa = mon.get_workarea()
                return (
                    max(640, min(1200, int(wa.width * 0.94))),
                    max(480, min(740, int(wa.height * 0.90))),
                )
    except Exception:
        pass
    return (1160, 700)


def _configure_gtk_window(window) -> None:
    """Attach themed GTK HeaderBar, live theme-sync watcher, icon/WMClass, and WebKitGTK mic hooks."""
    try:
        from gi.repository import Gdk, GLib, Gtk  # type: ignore

        _kiosk_mode = _detect_game_or_touch_mode()
        _ui_zoom = _compute_handheld_zoom()
        try:
            if _kiosk_mode:
                GLib.idle_add(lambda: (window.set_decorated(False) if hasattr(window, "set_decorated") else None, window.fullscreen() if hasattr(window, "fullscreen") else None, False)[2])
            else:
                GLib.idle_add(lambda: (window.maximize(), False)[1])
        except Exception:
            pass
        css_provider = Gtk.CssProvider()
        screen = Gdk.Screen.get_default()
        if screen is not None:
            Gtk.StyleContext.add_provider_for_screen(
                screen, css_provider, Gtk.STYLE_PROVIDER_PRIORITY_USER
            )

        state_watch = {"mtime": -1.0, "headerbars": []}

        def _apply_theme_to_gtk(force: bool = False) -> None:
            prefs_file = (
                Path(os.environ.get("GEMMA_STUDIO_DATA_DIR", str(Path.home() / ".local" / "share" / "gemma-studio")))
                / "theme_prefs.json"
            )
            cur_mtime = prefs_file.stat().st_mtime if prefs_file.is_file() else 0.0
            if not force and cur_mtime == state_watch["mtime"]:
                return
            state_watch["mtime"] = cur_mtime
            pal = _load_palette()
            try:
                settings = Gtk.Settings.get_default()
                if settings is not None:
                    settings.set_property("gtk-application-prefer-dark-theme", pal.get("mode", "dark") == "dark")
            except Exception:
                pass
            try:
                css_provider.load_from_data(_build_gtk_header_css(pal))
            except Exception:
                pass
            for hb in state_watch["headerbars"]:
                try:
                    hb.set_subtitle(pal.get("label", ""))
                except Exception:
                    pass

        def _apply() -> bool:
            attached = False
            try:
                toplevels = Gtk.Window.list_toplevels()
            except Exception:
                toplevels = []

            pal = _load_palette()
            for top in toplevels:
                # v10.5.2 hotfix: NEVER hook Gtk.Dialog, FileChooser, or non-WebView popups
                try:
                    if isinstance(top, Gtk.Dialog) or top.get_type_hint() != Gdk.WindowTypeHint.NORMAL:
                        continue
                except Exception:
                    pass
                views_check: list = []
                _find_webkit_views(top, views_check)
                if not views_check:
                    continue
                try:
                    top.set_title("Gemma Studio")
                    if hasattr(top, "set_icon_name"):
                        top.set_icon_name("gemma-studio")
                    if ICON_PNG.is_file() and hasattr(top, "set_icon_from_file"):
                        top.set_icon_from_file(str(ICON_PNG))
                    if hasattr(top, "set_role"):
                        top.set_role("gemma-studio")
                    # In Game Mode / Touch Kiosk: frameless fullscreen (zero - □ × chrome)
                    if _kiosk_mode:
                        if hasattr(top, "set_decorated"):
                            top.set_decorated(False)
                        if hasattr(top, "fullscreen"):
                            top.fullscreen()
                    # On standard desktop: attach custom theme-matched GTK3 HeaderBar once
                    elif not getattr(top, "_gemma_hb_attached", False) and hasattr(top, "set_titlebar"):
                        hb = Gtk.HeaderBar()
                        hb.set_show_close_button(True)
                        hb.set_title("Gemma Studio")
                        hb.set_subtitle(pal.get("label", ""))
                        hb.get_style_context().add_class("gemma-themed-hb")
                        hb.show_all()
                        top.set_titlebar(hb)
                        top._gemma_hb_attached = True
                        state_watch["headerbars"].append(hb)
                    if not getattr(top, "_gemma_close_hooked", False):
                        def _on_gtk_delete(*_args) -> bool:
                            _perform_full_shutdown(force_exit_after=3.5)
                            try:
                                Gtk.main_quit()
                            except Exception:
                                pass
                            return False
                        top.connect("delete-event", _on_gtk_delete)
                        top._gemma_close_hooked = True
                        _apply_theme_to_gtk(force=True)
                except Exception:
                    pass

                views: list = []
                _find_webkit_views(top, views)
                for wv in views:
                    attached = True
                    try:
                        if _ui_zoom != 1.0 and hasattr(wv, "set_zoom_level"):
                            wv.set_zoom_level(_ui_zoom)
                    except Exception:
                        pass
                    try:
                        settings = wv.get_settings()
                        if settings is not None:
                            for prop in ("enable_media_stream", "enable_webaudio", "enable_mediasource"):
                                setter = f"set_{prop}"
                                if hasattr(settings, setter):
                                    getattr(settings, setter)(True)
                                elif hasattr(settings, "set_property"):
                                    try:
                                        settings.set_property(prop.replace("_", "-"), True)
                                    except Exception:
                                        pass
                    except Exception:
                        pass
                    try:
                        if not getattr(wv, "_gemma_perm_hooked", False):
                            wv.connect("permission-request", _on_permission_request)
                            wv._gemma_perm_hooked = True
                    except Exception:
                        pass
            return not attached

        retries = {"n": 0}

        def _tick() -> bool:
            retries["n"] += 1
            still_waiting = _apply()
            return still_waiting and retries["n"] < 20

        _GTK_THEME_SYNC_HOOKS["apply"] = lambda: GLib.idle_add(lambda: (_apply_theme_to_gtk(force=True), False)[1])

        _apply_theme_to_gtk(force=True)
        GLib.timeout_add(150, _tick)
    except Exception:
        pass


def _health_ok(timeout: float = 0.6) -> bool:
    try:
        with urllib.request.urlopen(f"{URL}/api/health", timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def _post_json(path: str, payload: bytes = b"{}", timeout: float = 2.5) -> None:
    try:
        req = urllib.request.Request(
            f"{URL}{path}",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=timeout).close()
    except Exception:
        pass


_SHUTDOWN_LOCK = threading.Lock()
_SHUTDOWN_DONE = False
_UVICORN_SERVER: dict[str, object] = {"server": None}
_STARTED_BACKEND_IN_PROCESS = False


def _kill_own_child_processes(timeout: float = 2.0) -> None:
    """Terminate any child processes spawned by this desktop shell PID."""
    my_pid = os.getpid()
    proc_root = Path("/proc")
    if not proc_root.is_dir():
        return
    children: list[int] = []
    for entry in proc_root.iterdir():
        if not entry.name.isdigit():
            continue
        pid = int(entry.name)
        if pid == my_pid:
            continue
        try:
            stat_txt = (entry / "stat").read_text(encoding="utf-8", errors="ignore")
            rparen = stat_txt.rfind(")")
            if rparen == -1:
                continue
            ppid = int(stat_txt[rparen + 2 :].split()[1])
            if ppid == my_pid:
                children.append(pid)
        except Exception:
            continue
    for pid in children:
        try:
            os.kill(pid, signal.SIGTERM)
        except Exception:
            pass
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        alive = []
        for pid in children:
            try:
                os.kill(pid, 0)
                alive.append(pid)
            except Exception:
                pass
        if not alive:
            break
        time.sleep(0.1)
    for pid in children:
        try:
            os.kill(pid, signal.SIGKILL)
        except Exception:
            pass


def _perform_full_shutdown(*, force_exit_after: float = 3.5) -> None:
    """Idempotent full teardown: boost restore, backend shutdown, uvicorn stop, child cleanup, hard-exit watchdog."""
    global _SHUTDOWN_DONE
    with _SHUTDOWN_LOCK:
        if _SHUTDOWN_DONE:
            return
        _SHUTDOWN_DONE = True

    def _watchdog() -> None:
        time.sleep(force_exit_after)
        os._exit(0)

    if force_exit_after > 0:
        threading.Thread(target=_watchdog, daemon=True, name="gemma-exit-watchdog").start()

    # 1. Restore system boost & ask backend to cleanly stop embedded node, RPC pool, voice, children
    _post_json("/api/system/boost/restore", b"{}", timeout=1.5)
    _post_json("/api/system/shutdown", b"{}", timeout=2.5)

    # 2. If uvicorn runs in-process, tell it to stop serving immediately
    srv = _UVICORN_SERVER.get("server")
    if srv is not None:
        try:
            srv.should_exit = True  # type: ignore[attr-defined]
        except Exception:
            pass

    # 3. Cleanly terminate any remaining child processes spawned by this shell
    try:
        _kill_own_child_processes(timeout=1.5)
    except Exception:
        pass


def _ensure_backend_running() -> bool:
    global _STARTED_BACKEND_IN_PROCESS
    if _health_ok():
        return True

    def _serve() -> None:
        import uvicorn
        from backend.main import app as fastapi_app

        config = uvicorn.Config(
            fastapi_app,
            host=os.environ.get("GEMMA_STUDIO_HOST", "0.0.0.0"),
            port=PORT,
            log_level="error",
            access_log=False,
            limit_concurrency=16,
        )
        server = uvicorn.Server(config)
        _UVICORN_SERVER["server"] = server
        server.run()

    _STARTED_BACKEND_IN_PROCESS = True
    t = threading.Thread(target=_serve, daemon=True, name="gemma-uvicorn")
    t.start()
    for _ in range(50):
        if _health_ok(0.35):
            return True
        time.sleep(0.15)
    return False


def main() -> int:

    try:
        import subprocess as _sp
        _art_py = Path(__file__).resolve().parent / 'steam_art_installer.py'
        if _art_py.is_file():
            _sp.Popen([sys.executable, str(_art_py)], stdout=_sp.DEVNULL, stderr=_sp.DEVNULL)
    except Exception:
        pass
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    os.environ.setdefault("WEBKIT_DISABLE_DMABUF_RENDERER", "1")
    os.environ.setdefault("GTK_USE_PORTAL", "0")

    _init_gtk_identity()

    if not _ensure_backend_running():
        print("Gemma Studio backend failed to start. Check ~/.local/share/gemma-studio/server.log", file=sys.stderr)
        return 1

    _post_json("/api/system/boost/engage", b'{"force":false}')
    pal = _load_palette()
    try:
        import webview  # type: ignore

        kiosk_mode = _detect_game_or_touch_mode()
        launch_url = f"{URL}?kiosk=1&touch=1" if kiosk_mode else URL
        init_w, init_h = _safe_initial_window_size()
        win = webview.create_window(
            title="Gemma Studio",
            url=launch_url,
            width=init_w,
            height=init_h,
            min_size=(480, 360) if kiosk_mode else (640, 480),
            maximized=not kiosk_mode,
            fullscreen=kiosk_mode,
            frameless=kiosk_mode,
            background_color=pal.get("bg", "#0c0f16"),
            text_select=True,
            js_api=_WindowBridge(),
        )
        def _on_window_closed() -> None:
            _perform_full_shutdown(force_exit_after=3.5)

        try:
            win.events.closed += _on_window_closed
        except Exception:
            pass
        atexit.register(lambda: _perform_full_shutdown(force_exit_after=0))
        for _sig in (signal.SIGTERM, signal.SIGINT):
            try:
                signal.signal(_sig, lambda _s, _f: (_perform_full_shutdown(force_exit_after=2.5), os._exit(0)))
            except Exception:
                pass
        try:
            webview.start(func=_configure_gtk_window, args=(win,), gui="gtk", private_mode=False)
        except Exception:
            webview.start(func=_configure_gtk_window, args=(win,), private_mode=False)
        _perform_full_shutdown(force_exit_after=2.0)
        os._exit(0)
    except Exception as exc:
        print(f"Native WebKitGTK window unavailable ({exc}); launching standalone app window.", file=sys.stderr)
        import shutil as _shutil
        import subprocess as _sp

        _app_browsers = [
            "google-chrome",
            "google-chrome-stable",
            "chromium",
            "chromium-browser",
            "brave-browser",
            "microsoft-edge",
            "vivaldi",
        ]
        _bin = next((_shutil.which(b) for b in _app_browsers if _shutil.which(b)), None)
        if _bin:
            _prof = Path.home() / ".local" / "share" / "gemma-studio" / "app-window-profile"
            _prof.mkdir(parents=True, exist_ok=True)
            _cmd = [
                _bin,
                f"--app={URL}",
                "--class=gemma-studio",
                "--new-window",
                f"--user-data-dir={_prof}",
                "--no-first-run",
                "--no-default-browser-check",
            ]
            try:
                _proc = _sp.Popen(_cmd, stdout=_sp.DEVNULL, stderr=_sp.DEVNULL)
                _proc.wait()
                return 0
            except Exception as _bexc:
                print(f"Standalone app window launch failed ({_bexc}); falling back to default browser.", file=sys.stderr)
        import webbrowser

        webbrowser.open(URL)
        return 0
    finally:
        _perform_full_shutdown(force_exit_after=0)


if __name__ == "__main__":
    raise SystemExit(main())
