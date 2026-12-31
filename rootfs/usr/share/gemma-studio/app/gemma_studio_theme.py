r"""Shared Theme Registry for Gemma Studio v10.5.2 (Main App + GTK3 Titlebar + Updater + Quick-Ask).

Persists the user's active theme + dark/light mode preference in:
    ~/.local/share/gemma-studio/theme_prefs.json  (Linux)
    %LOCALAPPDATA%\GemmaStudio\theme_prefs.json   (Windows)
    ~/Library/Application Support/GemmaStudio/theme_prefs.json (macOS)

Includes universal cross-platform OS Light/Dark auto-detection (Linux GNOME/KDE/XFCE/MATE/Cinnamon/
XDG Desktop Portal/GTK configs, Windows 10/11 Registry, macOS AppleInterfaceStyle) so every window
automatically matches the host OS color scheme right at startup.
"""
from __future__ import annotations

import configparser
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path


def _default_data_dir() -> Path:
    env_dir = os.environ.get("GEMMA_STUDIO_DATA_DIR")
    if env_dir:
        return Path(env_dir)
    if sys.platform == "win32":
        local_app = os.environ.get("LOCALAPPDATA")
        if local_app:
            return Path(local_app) / "GemmaStudio"
        return Path.home() / "AppData" / "Local" / "GemmaStudio"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "GemmaStudio"
    return Path.home() / ".local" / "share" / "gemma-studio"


DATA_DIR = _default_data_dir()
THEME_PREFS_FILE = DATA_DIR / "theme_prefs.json"

_OS_SCHEME_CACHE: tuple[float, str] = (0.0, "dark")
_OS_SCHEME_TTL = 5.0


def _run_quick(cmd: list[str], timeout: float = 0.7) -> tuple[int, str]:
    try:
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return res.returncode, (res.stdout or "").strip()
    except Exception:
        return 1, ""


def _detect_linux_kde_scheme() -> str | None:
    cfg_path = Path.home() / ".config" / "kdeglobals"
    if not cfg_path.is_file():
        return None
    try:
        cp = configparser.ConfigParser(interpolation=None)
        cp.read(cfg_path, encoding="utf-8")
        # Check window background RGB luminance first (most accurate for KDE Plasma)
        bg_raw = cp.get("Colors:Window", "BackgroundNormal", fallback="").strip()
        if bg_raw:
            parts = [int(x.strip()) for x in bg_raw.split(",") if x.strip().isdigit()]
            if len(parts) >= 3:
                lum = 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]
                return "dark" if lum < 128 else "light"
        scheme_name = cp.get("General", "ColorScheme", fallback="").strip().lower()
        if scheme_name:
            if "dark" in scheme_name or "noir" in scheme_name or "black" in scheme_name:
                return "dark"
            if "light" in scheme_name or "breeze" in scheme_name:
                return "light"
    except Exception:
        pass
    return None


def _detect_linux_gtk_ini() -> str | None:
    for ver in ("gtk-4.0", "gtk-3.0"):
        ini = Path.home() / ".config" / ver / "settings.ini"
        if not ini.is_file():
            continue
        try:
            cp = configparser.ConfigParser(interpolation=None)
            cp.read(ini, encoding="utf-8")
            if cp.has_section("Settings"):
                prefer_dark = cp.get("Settings", "gtk-application-prefer-dark-theme", fallback="").strip().lower()
                if prefer_dark in ("1", "true", "yes"):
                    return "dark"
                if prefer_dark in ("0", "false", "no"):
                    return "light"
                theme_name = cp.get("Settings", "gtk-theme-name", fallback="").strip().lower()
                if theme_name:
                    if "dark" in theme_name:
                        return "dark"
                    return "light"
        except Exception:
            pass
    return None


def detect_os_color_scheme(force: bool = False) -> str:
    """Detect the host OS Light/Dark preference across Windows, macOS, and any Linux desktop."""
    global _OS_SCHEME_CACHE
    now = time.monotonic()
    if not force and _OS_SCHEME_CACHE[0] > 0.0 and (now - _OS_SCHEME_CACHE[0]) < _OS_SCHEME_TTL:
        return _OS_SCHEME_CACHE[1]

    detected: str | None = None

    # 1. Windows 10/11 Registry (AppsUseLightTheme: 0 = dark, 1 = light)
    if sys.platform == "win32":
        try:
            import winreg  # type: ignore
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            ) as key:
                val, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
                detected = "light" if int(val) == 1 else "dark"
        except Exception:
            rc, out = _run_quick([
                "reg", "query",
                r"HKCU\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
                "/v", "AppsUseLightTheme",
            ])
            if rc == 0 and out:
                detected = "light" if "0x1" in out.lower() else "dark"

    # 2. macOS (AppleInterfaceStyle == Dark when dark mode is enabled; absent when light)
    elif sys.platform == "darwin":
        rc, out = _run_quick(["defaults", "read", "-g", "AppleInterfaceStyle"])
        detected = "dark" if (rc == 0 and "dark" in out.lower()) else "light"

    # 3. Linux / BSD (XDG Desktop Portal -> GNOME/Ubuntu/Fedora gsettings -> KDE -> XFCE/Cinnamon/MATE -> GTK INI)
    else:
        # 3a. Explicit GTK_THEME env var override (instant)
        gtk_env = os.environ.get("GTK_THEME", "").strip().lower()
        if gtk_env:
            if ":dark" in gtk_env or "-dark" in gtk_env or gtk_env.endswith("dark"):
                detected = "dark"
            elif ":light" in gtk_env or "-light" in gtk_env:
                detected = "light"

        # 3b. Freedesktop XDG Desktop Portal (universal across GNOME 42+, KDE 5.24+/6, Cosmic, Hyprland, Sway)
        if detected is None and shutil.which("gdbus"):
            rc, out = _run_quick([
                "gdbus", "call", "--session",
                "--dest", "org.freedesktop.portal.Desktop",
                "--object-path", "/org/freedesktop/portal/desktop",
                "--method", "org.freedesktop.portal.Settings.Read",
                "org.freedesktop.appearance", "color-scheme",
            ], timeout=0.8)
            if rc == 0 and out:
                # Portal spec: 1 = prefer dark, 2 = prefer light, 0 = no preference
                if "uint32 1" in out or "<1>" in out:
                    detected = "dark"
                elif "uint32 2" in out or "<2>" in out:
                    detected = "light"

        # 3c. GNOME / Fedora / Ubuntu / Pop!_OS gsettings
        if detected is None and shutil.which("gsettings"):
            rc, out = _run_quick(["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"])
            low = out.lower()
            if rc == 0 and "dark" in low:
                detected = "dark"
            elif rc == 0 and "light" in low:
                detected = "light"
            else:
                # Check GNOME gtk-theme name (handles GNOME < 42 or themes using -dark suffix)
                rc2, out2 = _run_quick(["gsettings", "get", "org.gnome.desktop.interface", "gtk-theme"])
                if rc2 == 0 and out2:
                    detected = "dark" if "dark" in out2.lower() else "light"

        # 3d. KDE Plasma (~/.config/kdeglobals)
        if detected is None:
            detected = _detect_linux_kde_scheme()

        # 3e. XFCE / Cinnamon / MATE
        if detected is None and shutil.which("xfconf-query"):
            rc, out = _run_quick(["xfconf-query", "-c", "xsettings", "-p", "/Net/ThemeName"])
            if rc == 0 and out:
                detected = "dark" if "dark" in out.lower() else "light"
        if detected is None and shutil.which("gsettings"):
            for schema in ("org.cinnamon.desktop.interface", "org.mate.interface"):
                rc, out = _run_quick(["gsettings", "get", schema, "gtk-theme"])
                if rc == 0 and out:
                    detected = "dark" if "dark" in out.lower() else "light"
                    break

        # 3f. GTK 3/4 settings.ini
        if detected is None:
            detected = _detect_linux_gtk_ini()

        # 3g. Terminal COLORFGBG fallback (e.g. "15;0" -> dark, "0;15" -> light)
        if detected is None:
            cfgbg = os.environ.get("COLORFGBG", "")
            if ";" in cfgbg:
                try:
                    bg_idx = int(cfgbg.split(";")[-1])
                    detected = "light" if bg_idx >= 7 else "dark"
                except Exception:
                    pass

    final = detected if detected in ("dark", "light") else "dark"
    _OS_SCHEME_CACHE = (now, final)
    return final


THEME_LABELS: dict[str, str] = {
    "obsidian": "Obsidian",
    "light": "Alabaster",
    "caliber-steel": "Caliber Steel",
    "caliber-blueprint": "Blueprint",
    "caliber-paper": "Caliber Paper",
    "parchment-ink": "Parchment Ink",
    "graph-paper": "Graph Paper Lab",
    "matcha-zen": "Matcha Zen",
    "hacker-terminal": "Hacker CRT",
    "hacker-red": "Hacker Red CRT",
    "cyber-gold": "Cyber Gold",
    "cyberpunk-2099": "Cyberpunk 2099",
    "neon-tokyo": "Neon Tokyo",
    "arctic-violet": "Arctic Violet",
    "bubblegum-pop": "Bubblegum Pop",
    "sunset": "Sunset Rose",
    "fedora": "Fedora Libadwaita",
    "super-famicom": "Super Famicom",
}

# (bg, surface, surface_2, border, fg, muted, accent, accent_fg, accent_hover)
_DARK_PALETTES: dict[str, tuple[str, ...]] = {
    "obsidian":          ("#0d1017", "#151924", "#1d2333", "#2b3348", "#e8ecf5", "#96a1b8", "#38bdf8", "#08121c", "#0ea5e9"),
    "light":             ("#13151a", "#1b1e26", "#252934", "#353b4a", "#eef1f6", "#9ca4b4", "#60a5fa", "#091322", "#3b82f6"),
    "caliber-steel":     ("#0f1318", "#171d24", "#202833", "#313d4d", "#e4eaf2", "#8e9eb0", "#38bdf8", "#07131d", "#0284c7"),
    "caliber-blueprint": ("#0a1526", "#10203a", "#172d50", "#264677", "#e6f1ff", "#8fb3de", "#38bdf8", "#051424", "#0ea5e9"),
    "caliber-paper":     ("#171512", "#211e1a", "#2b2721", "#3e3830", "#f2ece1", "#afa493", "#e09f3e", "#1a1308", "#c88628"),
    "parchment-ink":     ("#1c1712", "#272019", "#342a21", "#4d3e30", "#f5ead6", "#bca88e", "#d49b54", "#1b130a", "#c0843c"),
    "graph-paper":       ("#0d161d", "#13212c", "#1b2e3d", "#2c4960", "#e6f4ff", "#8cb1cc", "#22d3ee", "#04161c", "#06b6d4"),
    "matcha-zen":        ("#111713", "#19221c", "#222e26", "#35473b", "#ebf5ed", "#95b09c", "#6ee7b7", "#081c13", "#34d399"),
    "hacker-terminal":   ("#040905", "#09130b", "#0f1f13", "#1c4024", "#d8ffe0", "#68b878", "#00ff66", "#021408", "#00d957"),
    "hacker-red":        ("#080203", "#120407", "#1d070c", "#520d1c", "#ffe6eb", "#d97a8e", "#ff1744", "#190206", "#ff0033"),
    "cyber-gold":        ("#0b0905", "#151108", "#211b0d", "#524018", "#fff6df", "#c7b07c", "#ffd000", "#171102", "#e5b800"),
    "cyberpunk-2099":    ("#0a0a0f", "#14141f", "#1f1f30", "#4f4614", "#f8f9fa", "#a8adbd", "#fcee0a", "#0c0c12", "#e5d700"),
    "neon-tokyo":        ("#090612", "#130c24", "#1f143a", "#47256e", "#f9edff", "#ba94db", "#ff2e97", "#180412", "#e61980"),
    "arctic-violet":     ("#0b0915", "#141026", "#1e1838", "#342a5c", "#f0ebff", "#a598cc", "#a855f7", "#140821", "#9333ea"),
    "bubblegum-pop":     ("#1c1020", "#29182f", "#382140", "#663a70", "#fff0fa", "#d9a5cb", "#ff6ec7", "#21071a", "#f54bb4"),
    "sunset":            ("#140d14", "#1f1420", "#2c1d2e", "#462e49", "#faeef6", "#ba98b2", "#fb7185", "#1f080e", "#f43f5e"),
    "fedora":            ("#1c1c1e", "#252528", "#303034", "#424248", "#f2f2f5", "#a0a0ab", "#3584e4", "#ffffff", "#1c71d8"),
    "super-famicom":     ("#181622", "#232032", "#2e2a42", "#464062", "#f2f0fa", "#a8a2c4", "#7c6cf6", "#ffffff", "#6352e8"),
}

_LIGHT_PALETTES: dict[str, tuple[str, ...]] = {
    "obsidian":          ("#f3f6fb", "#ffffff", "#e7edf6", "#cbd5e1", "#0f172a", "#475569", "#0284c7", "#ffffff", "#0369a1"),
    "light":             ("#f8f9fb", "#ffffff", "#edf1f5", "#d4dbe5", "#111827", "#4b5563", "#2563eb", "#ffffff", "#1d4ed8"),
    "caliber-steel":     ("#eff3f8", "#ffffff", "#e2e9f1", "#c2cfde", "#0f1c2e", "#4b6078", "#0284c7", "#ffffff", "#0369a1"),
    "caliber-blueprint": ("#eef5ff", "#ffffff", "#dceafe", "#b6d2f7", "#0c2240", "#3d5d88", "#1d4ed8", "#ffffff", "#1e40af"),
    "caliber-paper":     ("#f7f2e8", "#fffdf8", "#ede5d5", "#d6cab4", "#241d15", "#695b49", "#b45309", "#ffffff", "#92400e"),
    "parchment-ink":     ("#f5ecd9", "#fdf8ec", "#eadcc2", "#d1be9c", "#2b2116", "#6e5c47", "#9a3412", "#ffffff", "#7c2d12"),
    "graph-paper":       ("#f4f9fc", "#ffffff", "#e5f1f8", "#bdd7e8", "#102433", "#4c6a80", "#0284c7", "#ffffff", "#0369a1"),
    "matcha-zen":        ("#f3f7f2", "#fbfdf9", "#e4efe2", "#c3d8bf", "#1a2b1d", "#526b56", "#15803d", "#ffffff", "#166534"),
    "hacker-terminal":   ("#effaf2", "#ffffff", "#dcf5e3", "#a7e0b8", "#082914", "#2f6e45", "#15803d", "#ffffff", "#166534"),
    "hacker-red":        ("#fff1f3", "#ffffff", "#ffe0e6", "#f7b2c0", "#29060d", "#873345", "#e11d48", "#ffffff", "#be123c"),
    "cyber-gold":        ("#fcf8ee", "#fffdf7", "#f5ebd3", "#dec78a", "#261c06", "#735d28", "#b8860b", "#ffffff", "#966b06"),
    "cyberpunk-2099":    ("#faf8eb", "#ffffff", "#f2eec9", "#d6cc6b", "#14141c", "#525266", "#d90429", "#ffffff", "#b80021"),
    "neon-tokyo":        ("#fdf2fa", "#ffffff", "#fae1f3", "#ebb5db", "#260b21", "#78426d", "#db2777", "#ffffff", "#be185d"),
    "arctic-violet":     ("#f5f2ff", "#ffffff", "#eae3ff", "#cfc0fa", "#1c1038", "#5b4a87", "#7c3aed", "#ffffff", "#6d28d9"),
    "bubblegum-pop":     ("#fff0f8", "#ffffff", "#ffe0f2", "#f7b8df", "#300d24", "#8a4a73", "#ec4899", "#ffffff", "#db2777"),
    "sunset":            ("#fdf3f6", "#ffffff", "#fae3ea", "#edc1d0", "#29101c", "#7a4d62", "#e11d48", "#ffffff", "#be123c"),
    "fedora":            ("#f4f4f6", "#ffffff", "#e8e8ec", "#cfcfd6", "#1e1e24", "#5c5c68", "#1c71d8", "#ffffff", "#1a5fb4"),
    "super-famicom":     ("#efedf5", "#faf9fd", "#e1ddf0", "#c3bcdb", "#1f1b2e", "#5b5475", "#5b46e8", "#ffffff", "#4935d4"),
}


def load_theme_prefs(force_os_detect: bool = False) -> dict[str, str]:
    p = Path(os.environ.get("GEMMA_STUDIO_DATA_DIR", str(_default_data_dir()))) / "theme_prefs.json"
    os_mode = detect_os_color_scheme(force=force_os_detect)
    if p.is_file():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                t = str(data.get("theme") or "obsidian").strip()
                if t not in THEME_LABELS:
                    t = "obsidian"
                raw_pref = str(data.get("mode_pref") or "").strip().lower()
                if raw_pref in ("dark", "light"):
                    return {"theme": t, "mode": raw_pref, "mode_pref": raw_pref, "os_mode": os_mode}
                # Default (including auto or legacy prefs without mode_pref): follow OS automatically
                return {"theme": t, "mode": os_mode, "mode_pref": "auto", "os_mode": os_mode}
        except Exception:
            pass
    return {"theme": "obsidian", "mode": os_mode, "mode_pref": "auto", "os_mode": os_mode}


def save_theme_prefs(theme: str, mode: str, mode_pref: str | None = None) -> dict[str, str]:
    t = (theme or "obsidian").strip()
    if t not in THEME_LABELS:
        t = "obsidian"
    os_mode = detect_os_color_scheme()
    pref = (mode_pref or "").strip().lower()
    if pref not in ("auto", "dark", "light"):
        raw_m = (mode or "auto").strip().lower()
        pref = raw_m if raw_m in ("auto", "dark", "light") else "auto"
    resolved = os_mode if pref == "auto" else pref
    base = Path(os.environ.get("GEMMA_STUDIO_DATA_DIR", str(_default_data_dir())))
    base.mkdir(parents=True, exist_ok=True)
    p = base / "theme_prefs.json"
    payload = {"theme": t, "mode": resolved, "mode_pref": pref, "os_mode": os_mode}
    p.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def get_tk_palette(theme: str | None = None, mode: str | None = None) -> dict[str, str]:
    prefs = load_theme_prefs()
    t = theme if theme in THEME_LABELS else prefs["theme"]
    m = mode if mode in ("dark", "light") else prefs["mode"]
    table = _LIGHT_PALETTES if m == "light" else _DARK_PALETTES
    bg, surf, surf2, brd, fg, muted, acc, acc_fg, acc_hov = table.get(t, _DARK_PALETTES["obsidian"])
    return {
        "theme": t,
        "mode": m,
        "mode_pref": prefs.get("mode_pref", "auto"),
        "os_mode": prefs.get("os_mode", m),
        "label": f"{THEME_LABELS.get(t, t.title())} · {'Light' if m == 'light' else 'Dark'}",
        "bg": bg,
        "surface": surf,
        "surface_2": surf2,
        "border": brd,
        "fg": fg,
        "muted": muted,
        "accent": acc,
        "accent_fg": acc_fg,
        "accent_hover": acc_hov,
        "green": "#16a34a" if m == "light" else "#4ade80",
        "err": "#dc2626" if m == "light" else "#f87171",
    }
