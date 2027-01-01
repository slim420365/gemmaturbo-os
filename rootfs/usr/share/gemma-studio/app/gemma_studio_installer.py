#!/usr/bin/env python3
"""Gemma Studio v10.5.2 — Visual GUI Installer & Online/Local Updater.

Uses uniform GNOME className ('gemma-studio-updater' / 'gemma-studio-installer') so Dash-to-Dock
displays the proper name & squircle icon instead of a Python script name.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
except Exception:
    sys.exit(2)

APP_DIR = Path(__file__).resolve().parent
INSTALL_CORE = APP_DIR / "scripts" / "gemma-studio-install.sh"
INSTALL_DIR = Path(os.environ.get("GEMMA_STUDIO_DATA_DIR", str(Path.home() / ".local" / "share" / "gemma-studio")))
NEW_VERSION = (APP_DIR / "VERSION").read_text(encoding="utf-8").strip() if (APP_DIR / "VERSION").is_file() else "10.5.2"

if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))
try:
    import gemma_studio_theme as theme_mod  # noqa: E402
except Exception:
    theme_mod = None
import gemma_studio_updater as updater  # noqa: E402

IS_STANDALONE_UPDATER = "--mode=updater" in sys.argv
IS_EXISTING_INSTALL = (INSTALL_DIR / "backend").is_dir() and (INSTALL_DIR / "VERSION").is_file()
INSTALLED_VERSION = (
    (INSTALL_DIR / "VERSION").read_text(encoding="utf-8").strip()
    if (INSTALL_DIR / "VERSION").is_file()
    else "previous"
)
IS_LOCAL_UPDATE = (not IS_STANDALONE_UPDATER) and IS_EXISTING_INSTALL

PAL = (
    theme_mod.get_tk_palette()
    if theme_mod is not None
    else {
        "label": "Obsidian · Dark",
        "bg": "#0d1017", "surface": "#151924", "surface_2": "#1d2333", "border": "#2b3348",
        "fg": "#e8ecf5", "muted": "#96a1b8", "accent": "#38bdf8", "accent_fg": "#08121c",
        "accent_hover": "#0ea5e9", "green": "#4ade80", "err": "#f87171",
    }
)
BG = PAL["bg"]
SURFACE = PAL["surface"]
SURFACE_2 = PAL["surface_2"]
BORDER = PAL["border"]
FG = PAL["fg"]
MUTED = PAL["muted"]
ACCENT = PAL["accent"]
ACCENT_DARK = PAL["accent_fg"]
ACCENT_HOVER = PAL["accent_hover"]
GREEN = PAL["green"]
ERR = PAL["err"]
THEME_BADGE = PAL["label"]

STEP_RE = re.compile(r"\[(\d+)/(\d+)\]\s*(.*)")


class InstallerApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        if IS_STANDALONE_UPDATER:
            title = f"Gemma Studio Updater — v{INSTALLED_VERSION}"
        elif IS_LOCAL_UPDATE:
            title = f"Gemma Studio Updater — v{INSTALLED_VERSION} → v{NEW_VERSION}"
        else:
            title = f"Gemma Studio v{NEW_VERSION} — Native Linux Installer"

        self.root.title(title)
        self.root.configure(bg=BG)
        self.root.geometry("860x600")
        self.root.minsize(740, 540)
        self.root.resizable(True, True)
        self._drag_x = 0
        self._drag_y = 0
        self._maximized = False
        self._saved_geom = "860x600"
        self._custom_chrome = False
        self._busy = False
        self._online_info: dict = {}
        self._start_live_theme_watch()

        icon_name = "updater.png" if (IS_LOCAL_UPDATE or IS_STANDALONE_UPDATER) else "installer.png"
        icon_path = APP_DIR / "assets" / "icons" / icon_name
        if not icon_path.is_file():
            icon_path = APP_DIR / "assets" / "gemma-studio.png"
        self._icon_img = None
        if icon_path.is_file():
            try:
                self._icon_img = tk.PhotoImage(file=str(icon_path))
                self.root.iconphoto(True, self._icon_img)
            except Exception:
                self._icon_img = None

        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "Gemma.Horizontal.TProgressbar",
            troughcolor=SURFACE_2,
            background=ACCENT,
            bordercolor=BORDER,
            lightcolor=ACCENT,
            darkcolor=ACCENT,
            thickness=10,
        )

        # Top accent strip
        tk.Frame(root, bg=ACCENT, height=3).pack(side="top", fill="x")

        # Responsive outer shell: fills cleanly when windowed, centers at max-width 960px when fullscreen
        self._outer = tk.Frame(root, bg=BG)
        self._outer.pack(side="top", fill="both", expand=True)
        self._shell = tk.Frame(self._outer, bg=BG)
        self._shell.pack(side="top", fill="both", expand=True, padx=16, pady=12)

        # 1. COMPACT HEADER CARD
        hdr = tk.Frame(self._shell, bg=SURFACE, padx=18, pady=14, highlightbackground=BORDER, highlightthickness=1)
        hdr.pack(side="top", fill="x", pady=(0, 10))

        if self._icon_img is not None:
            try:
                small = self._icon_img.subsample(max(1, self._icon_img.width() // 40))
                self._hdr_icon = small
                tk.Label(hdr, image=small, bg=SURFACE).pack(side="left", padx=(0, 12))
            except Exception:
                pass

        hdr_txt = tk.Frame(hdr, bg=SURFACE)
        hdr_txt.pack(side="left", fill="x", expand=True)
        if IS_STANDALONE_UPDATER:
            h_title = f"Gemma Studio Updater"
            h_sub = "Check GitHub for updates or install a local .zip — your chats, keys & settings stay intact."
        elif IS_LOCAL_UPDATE:
            h_title = f"Update Gemma Studio (v{INSTALLED_VERSION} → v{NEW_VERSION})"
            h_sub = "Existing install detected. Chats, settings, API keys & OAuth tokens are preserved."
        else:
            h_title = f"Install Gemma Studio v{NEW_VERSION}"
            h_sub = "Native Linux desktop app for local Ollama Gemma + Cloud Gemini."

        top_row = tk.Frame(hdr_txt, bg=SURFACE)
        top_row.pack(fill="x")
        self.header_title_lbl = tk.Label(top_row, text=h_title, bg=SURFACE, fg=FG, font=("Sans", 13, "bold"), anchor="w")
        self.header_title_lbl.pack(side="left", fill="x", expand=True)
        self.header_ver_pill = tk.Label(
            top_row,
            text=f"v{INSTALLED_VERSION or NEW_VERSION}",
            bg=SURFACE_2,
            fg=ACCENT,
            font=("Monospace", 9, "bold"),
            padx=9,
            pady=3,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        self.header_ver_pill.pack(side="right", padx=(8, 0))
        self._hdr_sub_lbl = tk.Label(
            hdr_txt, text=h_sub, bg=SURFACE, fg=MUTED, font=("Sans", 9), anchor="w", wraplength=620, justify="left"
        )
        self._hdr_sub_lbl.pack(fill="x", pady=(3, 0))

        # 2. SINGLE CLEAN BOTTOM ACTION BAR (no clutter, high-contrast buttons, never clips)
        foot = tk.Frame(self._shell, bg=SURFACE, padx=14, pady=10, highlightbackground=BORDER, highlightthickness=1)
        foot.pack(side="bottom", fill="x", pady=(10, 0))

        self.close_btn = tk.Button(
            foot,
            text="Close",
            command=self.root.destroy,
            bg=SURFACE_2,
            fg=FG,
            activebackground=BORDER,
            activeforeground=FG,
            relief="flat",
            padx=14,
            pady=7,
            font=("Sans", 9, "bold"),
            cursor="hand2",
        )
        self.close_btn.pack(side="right", padx=(8, 0))

        self.launch_btn = tk.Button(
            foot,
            text="▶ Launch Studio",
            command=self._launch_app,
            bg="#34d399",
            fg="#041a10",
            disabledforeground="#1e293b",
            activebackground="#10b981",
            activeforeground="#041a10",
            relief="flat",
            padx=14,
            pady=7,
            font=("Sans", 9, "bold"),
            cursor="hand2",
        )

        # Hidden compatibility vars so all existing callbacks remain 100% functional
        self._intent_var = tk.StringVar(value="balanced")
        self._hw_summary_var = tk.StringVar(value="Hardware ready.")
        self._ov_status_var = tk.StringVar(value="")
        self._notif_history: list[tuple[str, str, str]] = []
        self._notif_btn_var = tk.StringVar(value="Notifications (0)")
        self._ov_status_lbl = tk.Label(self._shell, textvariable=self._ov_status_var, bg=BG, fg=MUTED)
        self._ov_fix_btn = tk.Button(self._shell, text="Fix Auto-Sleep", command=self._run_overnight_fix)
        self._ov_open_btn = tk.Button(self._shell, text="Open Power Settings", command=self._open_power_settings)

        if IS_STANDALONE_UPDATER:
            self.local_zip_btn = tk.Button(
                foot,
                text="Local .zip…",
                command=self._pick_local_zip,
                bg=SURFACE_2,
                fg=FG,
                activebackground=BORDER,
                activeforeground=FG,
                relief="flat",
                padx=12,
                pady=7,
                font=("Sans", 9),
                cursor="hand2",
            )
            self.local_zip_btn.pack(side="left")

            rb_ok = bool(updater and hasattr(updater, "has_rollback_backup") and updater.has_rollback_backup())
            rb_ver = updater.get_rollback_version() if rb_ok else ""
            self.rollback_btn = tk.Button(
                foot,
                text=f"↩ Roll Back (v{rb_ver})" if rb_ok else "↩ Roll Back",
                command=self._rollback_last_update,
                bg=SURFACE_2,
                fg=FG,
                activebackground=BORDER,
                activeforeground=FG,
                relief="flat",
                padx=12,
                pady=7,
                font=("Sans", 9),
                cursor="hand2",
                state="normal" if rb_ok else "disabled",
            )
            if rb_ok:
                self.rollback_btn.pack(side="left", padx=(8, 0))

            # Clean "More ▴" in-window popover (immune to Wayland/X11 native Menubutton auto-close & auto-select bugs)
            self._more_popup: tk.Frame | None = None
            self._more_click_bind_id: str | None = None
            self._more_esc_bind_id: str | None = None
            self.more_btn = tk.Button(
                foot,
                text="More ▴",
                command=self._toggle_more_menu,
                bg=SURFACE_2,
                fg=FG,
                activebackground=BORDER,
                activeforeground=FG,
                relief="flat",
                padx=12,
                pady=7,
                font=("Sans", 9),
                cursor="hand2",
            )
            self.more_btn.pack(side="left", padx=(8, 0))

            # Keep attribute refs for any callback that toggles button state
            self.diag_btn = tk.Button(self._shell, text="Copy Diagnostics", command=self._copy_diagnostics)
            self.bench_btn = tk.Button(self._shell, text="Get Gemma Bench", command=self._download_bench_zip)

            self.action_btn = tk.Button(
                foot,
                text="⬇ Install Update",
                command=self._apply_online_update,
                bg=ACCENT,
                fg="#061826",
                disabledforeground="#475569",
                activebackground=ACCENT_HOVER,
                activeforeground="#061826",
                relief="flat",
                padx=16,
                pady=7,
                font=("Sans", 9, "bold"),
                cursor="hand2",
                state="disabled",
            )
            self.action_btn.pack(side="right")
        else:
            btn_label = f"Update to v{NEW_VERSION}" if IS_LOCAL_UPDATE else f"Install Gemma Studio v{NEW_VERSION}"
            self.action_btn = tk.Button(
                foot,
                text=btn_label,
                command=self._start_local_install,
                bg=ACCENT,
                fg="#061826",
                disabledforeground="#475569",
                activebackground=ACCENT_HOVER,
                activeforeground="#061826",
                relief="flat",
                padx=18,
                pady=7,
                font=("Sans", 9, "bold"),
                cursor="hand2",
            )
            self.action_btn.pack(side="right")

        # 3. MAIN BODY (fills vertical space cleanly, zero wasted side gaps)
        body = tk.Frame(self._shell, bg=BG)
        body.pack(side="top", fill="both", expand=True)

        if IS_STANDALONE_UPDATER:
            self._build_online_updater_controls(body)
        else:
            self._build_installer_options(body)

        prog_frame = tk.Frame(body, bg=BG)
        prog_frame.pack(fill="x", pady=(10, 6))
        self.status_var = tk.StringVar(
            value=(
                "Checking for updates…"
                if IS_STANDALONE_UPDATER
                else (
                    f"Ready to update Gemma Studio to v{NEW_VERSION}."
                    if IS_LOCAL_UPDATE
                    else "Choose your setup options, then click Install."
                )
            )
        )
        self.pct_var = tk.StringVar(value="0%")
        prow = tk.Frame(prog_frame, bg=BG)
        prow.pack(fill="x", pady=(0, 4))
        tk.Label(prow, textvariable=self.status_var, bg=BG, fg=FG, font=("Sans", 9, "bold"), anchor="w").pack(
            side="left", fill="x", expand=True
        )
        tk.Label(prow, textvariable=self.pct_var, bg=BG, fg=ACCENT, font=("Monospace", 9, "bold")).pack(side="right")

        self.progress = ttk.Progressbar(
            prog_frame, style="Gemma.Horizontal.TProgressbar", orient="horizontal", mode="determinate", maximum=100
        )
        self.progress.pack(fill="x")

        log_frame = tk.Frame(body, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1)
        log_frame.pack(fill="both", expand=True, pady=(6, 0))
        self.log_text = tk.Text(
            log_frame,
            bg=SURFACE,
            fg=FG,
            font=("Monospace", 9),
            relief="flat",
            padx=12,
            pady=10,
            height=9,
            wrap="word",
            state="disabled",
        )
        sb = tk.Scrollbar(log_frame, command=self.log_text.yview, bg=SURFACE_2, troughcolor=SURFACE)
        self.log_text.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.log_text.pack(side="left", fill="both", expand=True)

        # Dynamic responsive centering & wraplength on resize / fullscreen
        self._last_pad = -1
        self.root.bind("<Configure>", self._on_responsive_resize)

        if IS_STANDALONE_UPDATER:
            cfg = updater.load_update_config()
            if cfg.get("feed_url"):
                self.root.after(250, self._check_online)

    def _close_more_menu(self, _ev=None) -> None:
        if getattr(self, "_more_click_bind_id", None):
            try:
                self.root.unbind("<Button-1>", self._more_click_bind_id)
            except Exception:
                pass
            self._more_click_bind_id = None
        if getattr(self, "_more_esc_bind_id", None):
            try:
                self.root.unbind("<Escape>", self._more_esc_bind_id)
            except Exception:
                pass
            self._more_esc_bind_id = None
        pop = getattr(self, "_more_popup", None)
        if pop is not None:
            try:
                pop.destroy()
            except Exception:
                pass
            self._more_popup = None
        if hasattr(self, "more_btn"):
            try:
                self.more_btn.configure(text="More ▴", bg=SURFACE_2)
            except Exception:
                pass

    def _on_root_click_close_more(self, ev) -> None:
        pop = getattr(self, "_more_popup", None)
        if pop is None:
            return
        w = getattr(ev, "widget", None)
        while w is not None:
            if w is pop or w is getattr(self, "more_btn", None):
                return
            w = getattr(w, "master", None)
        self._close_more_menu()

    def _toggle_more_menu(self) -> None:
        if getattr(self, "_more_popup", None) is not None:
            self._close_more_menu()
            return
        pop = tk.Frame(
            self.root,
            bg=SURFACE,
            highlightbackground=ACCENT,
            highlightthickness=1,
            padx=4,
            pady=4,
        )
        items = [
            ("Repair Steam Tiles & Metadata", self._repair_steam_tiles),
            ("Verify Hardware & Recommend Setup", self._run_hw_verify),
            ("Copy Diagnostics", self._copy_diagnostics),
            ("Get Gemma Bench (.zip)", self._download_bench_zip),
            ("Open Power Settings", self._open_power_settings),
        ]
        for label, fn in items:
            def _make_cmd(callback=fn):
                def _run():
                    self._close_more_menu()
                    self.root.after(10, callback)
                return _run

            btn = tk.Button(
                pop,
                text=label,
                command=_make_cmd(),
                bg=SURFACE,
                fg=FG,
                activebackground=ACCENT,
                activeforeground="#061826",
                relief="flat",
                anchor="w",
                padx=12,
                pady=7,
                font=("Sans", 9),
                cursor="hand2",
            )
            btn.bind("<Enter>", lambda _e, b=btn: b.configure(bg=SURFACE_2))
            btn.bind("<Leave>", lambda _e, b=btn: b.configure(bg=SURFACE))
            btn.pack(fill="x", pady=1)

        self._more_popup = pop
        self.more_btn.configure(text="More ▾", bg=BORDER)
        self.root.update_idletasks()
        bx = self.more_btn.winfo_rootx() - self.root.winfo_rootx()
        by = self.more_btn.winfo_rooty() - self.root.winfo_rooty()
        pw = max(240, pop.winfo_reqwidth())
        ph = pop.winfo_reqheight()
        rw = max(self.root.winfo_width(), pw + 16)
        px = max(8, min(bx, rw - pw - 8))
        py = max(8, by - ph - 6)
        pop.place(x=px, y=py, width=pw)
        pop.lift()

        def _arm_dismiss() -> None:
            if getattr(self, "_more_popup", None) is pop:
                self._more_click_bind_id = self.root.bind("<Button-1>", self._on_root_click_close_more, add="+")
                self._more_esc_bind_id = self.root.bind("<Escape>", self._close_more_menu, add="+")

        self.root.after(60, _arm_dismiss)

    def _on_responsive_resize(self, ev=None) -> None:
        if ev is not None and ev.widget is not self.root:
            return
        if getattr(self, "_more_popup", None) is not None:
            self._close_more_menu()
        try:
            w = self.root.winfo_width()
            if w < 200:
                return
            max_content = 960
            pad_x = max(16, (w - max_content) // 2) if w > (max_content + 32) else 16
            if pad_x != self._last_pad:
                self._last_pad = pad_x
                self._shell.pack_configure(padx=pad_x)
            inner_w = max(380, min(w - 2 * pad_x, max_content) - 100)
            self._hdr_sub_lbl.configure(wraplength=inner_w)
            if hasattr(self, "release_lbl"):
                self.release_lbl.configure(wraplength=max(320, inner_w - 80))
            if hasattr(self, "release_notes_box"):
                self.release_notes_box.configure(wraplength=inner_w)
        except Exception:
            pass

    def _repair_steam_tiles(self) -> None:
        art_py = APP_DIR / "steam_art_installer.py"
        if not art_py.is_file():
            self._log("[WARN] steam_art_installer.py not found.")
            return
        try:
            r = subprocess.run([sys.executable, str(art_py), "--diagnose"], capture_output=True, text=True, timeout=20)
            out = (r.stdout or "").strip() or (r.stderr or "").strip()
            for line in out.splitlines():
                self._log(line)
            self.status_var.set("Steam tiles & metadata refreshed. Restart Steam to see updates.")
        except Exception as e:
            self._log(f"[ERR] Steam tile repair failed: {e}")

    def _build_installer_options(self, parent: tk.Frame) -> None:
        self.var_desktop_icon = tk.BooleanVar(value=True)
        self.var_updater_icon = tk.BooleanVar(value=True)
        self.var_tune = tk.BooleanVar(value=False)
        self.var_tailscale = tk.BooleanVar(value=False)
        self.var_clean_venv = tk.BooleanVar(value=False)

        box = tk.Frame(parent, bg=SURFACE, padx=14, pady=10, highlightbackground=BORDER, highlightthickness=1)
        box.pack(fill="x")

        tk.Label(
            box, text="Shortcuts & Desktop Icons", bg=SURFACE, fg=ACCENT, font=("Sans", 9, "bold"), anchor="w"
        ).pack(fill="x", pady=(0, 4))

        self._chk(box, "Add 'Gemma Studio' icon to Desktop & App Launcher", self.var_desktop_icon)
        self._chk(box, "Add 'Gemma Studio Updater' icon to Desktop & App Launcher", self.var_updater_icon)

        tk.Frame(box, bg=BORDER, height=1).pack(fill="x", pady=7)
        tk.Label(box, text="Optional System Setup", bg=SURFACE, fg=ACCENT, font=("Sans", 9, "bold"), anchor="w").pack(
            fill="x", pady=(0, 4)
        )
        self._chk(box, "Apply Ollama hardware tuning (Flash Attention + q8_0 KV cache)", self.var_tune)
        self._chk(box, "Enable Tailscale Remote Access (listen on 0.0.0.0:8420)", self.var_tailscale)
        if IS_LOCAL_UPDATE:
            self._chk(box, "Clean rebuild Python virtual environment (recommended if fixing broken deps)", self.var_clean_venv)

    def _build_online_updater_controls(self, parent: tk.Frame) -> None:
        cfg = updater.load_update_config()
        box = tk.Frame(parent, bg=SURFACE, padx=16, pady=12, highlightbackground=BORDER, highlightthickness=1)
        box.pack(fill="x")

        tk.Label(
            box,
            text="Release Feed",
            bg=SURFACE,
            fg=ACCENT,
            font=("Sans", 9, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 5))

        row = tk.Frame(box, bg=SURFACE)
        row.pack(fill="x")
        self.feed_var = tk.StringVar(value=(cfg.get("feed_url") or updater.DEFAULT_FEED_URL).strip())
        self.feed_entry = tk.Entry(
            row,
            textvariable=self.feed_var,
            bg=SURFACE_2,
            fg=FG,
            insertbackground=FG,
            relief="flat",
            font=("Monospace", 9),
        )
        self.feed_entry.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))
        _ctx = tk.Menu(self.feed_entry, tearoff=0)
        _ctx.add_command(label="Paste", command=lambda: self.feed_entry.event_generate("<<Paste>>"))
        _ctx.add_command(label="Select All", command=lambda: self.feed_entry.select_range(0, "end"))
        _ctx.add_command(label="Reset to Official GitHub Feed", command=lambda: self.feed_var.set(updater.DEFAULT_FEED_URL))
        self.feed_entry.bind("<Button-3>", lambda ev: _ctx.tk_popup(ev.x_root, ev.y_root))

        self.check_btn = tk.Button(
            row,
            text="Check Now",
            command=self._check_online,
            bg=ACCENT,
            fg="#061826",
            disabledforeground="#475569",
            relief="flat",
            padx=14,
            pady=6,
            font=("Sans", 9, "bold"),
            cursor="hand2",
        )
        self.check_btn.pack(side="right")

        status_row = tk.Frame(box, bg=SURFACE)
        status_row.pack(fill="x", pady=(10, 0))
        self.update_status_pill = tk.Label(
            status_row,
            text="Ready",
            bg=SURFACE_2,
            fg=MUTED,
            font=("Sans", 8, "bold"),
            padx=9,
            pady=3,
        )
        self.update_status_pill.pack(side="left")

        self.release_lbl = tk.Label(
            status_row,
            text="Click Check Now to check GitHub for the latest release, or pick a local .zip below.",
            bg=SURFACE,
            fg=FG,
            font=("Sans", 9),
            anchor="w",
            justify="left",
            wraplength=620,
        )
        self.release_lbl.pack(side="left", fill="x", expand=True, padx=(10, 0))

        self.release_notes_box = tk.Label(
            box,
            text="",
            bg=SURFACE_2,
            fg=FG,
            font=("Sans", 8),
            anchor="w",
            justify="left",
            wraplength=680,
            padx=10,
            pady=6,
        )

    def _chk(self, parent: tk.Frame, text: str, var: tk.BooleanVar) -> None:
        cb = tk.Checkbutton(
            parent,
            text=text,
            variable=var,
            bg=SURFACE,
            fg=FG,
            selectcolor=SURFACE_2,
            activebackground=SURFACE,
            activeforeground=FG,
            font=("Sans", 9),
            anchor="w",
            cursor="hand2",
        )
        cb.pack(fill="x", pady=1)


    def _start_live_theme_watch(self) -> None:
        """Live-sync Updater/Installer colors whenever theme_prefs.json changes in the main app."""
        prefs_file = INSTALL_DIR / "theme_prefs.json"
        self._watched_theme_mtime = prefs_file.stat().st_mtime if prefs_file.is_file() else 0.0
        self._cur_pal = dict(PAL)

        def _remap_tree(widget, old_p: dict[str, str], new_p: dict[str, str]) -> None:
            color_map = {
                old_p["bg"].lower(): new_p["bg"],
                old_p["surface"].lower(): new_p["surface"],
                old_p["surface_2"].lower(): new_p["surface_2"],
                old_p["border"].lower(): new_p["border"],
                old_p["fg"].lower(): new_p["fg"],
                old_p["muted"].lower(): new_p["muted"],
                old_p["accent"].lower(): new_p["accent"],
                old_p["accent_fg"].lower(): new_p["accent_fg"],
                old_p["accent_hover"].lower(): new_p["accent_hover"],
            }
            for opt in ("bg", "fg", "activebackground", "activeforeground", "highlightbackground", "highlightcolor", "insertbackground"):
                try:
                    cur = str(widget.cget(opt)).lower()
                    if cur in color_map:
                        widget.configure(**{opt: color_map[cur]})
                except Exception:
                    pass
            try:
                txt = str(widget.cget("text"))
                if txt.startswith("● ") and old_p.get("label", "") in txt:
                    widget.configure(text=f"● {new_p['label']}")
            except Exception:
                pass
            for child in widget.winfo_children():
                _remap_tree(child, old_p, new_p)

        def _sync_on_focus(_event=None) -> None:
            try:
                if theme_mod is not None and prefs_file.is_file():
                    mt = prefs_file.stat().st_mtime
                    if mt != self._watched_theme_mtime:
                        self._watched_theme_mtime = mt
                        new_p = theme_mod.get_tk_palette()
                        _remap_tree(self.root, self._cur_pal, new_p)
                        try:
                            ttk.Style().configure(
                                "Gemma.Horizontal.TProgressbar",
                                troughcolor=new_p["surface_2"],
                                background=new_p["accent"],
                                bordercolor=new_p["border"],
                                lightcolor=new_p["accent"],
                                darkcolor=new_p["accent"],
                            )
                        except Exception:
                            pass
                        self._cur_pal = new_p
            except Exception:
                pass

        self.root.bind("<FocusIn>", _sync_on_focus, add="+")

    def _append_log(self, line: str) -> None:
        def _do() -> None:
            self.log_text.configure(state="normal")
            self.log_text.insert("end", line + "\n")
            self.log_text.see("end")
            self.log_text.configure(state="disabled")

        self.root.after(0, _do)

    def _record_notif(self, status: str, level: str = "INFO") -> None:
        import time as _t
        msg = (status or "").strip()
        if not msg:
            return
        if self._notif_history and self._notif_history[0][2] == msg:
            return
        ts = _t.strftime("%H:%M:%S")
        self._notif_history.insert(0, (ts, level, msg))
        del self._notif_history[80:]
        self._notif_btn_var.set(f"Notifications ({len(self._notif_history)})")

    def _run_hw_verify(self) -> None:
        try:
            import hardware_advisor
            hw = hardware_advisor.scan_hardware()
            rec = hardware_advisor.recommend_setup(hw, self._intent_var.get())
            saved = hardware_advisor.save_initial_setup(rec)
            msg = (
                f"{hw['os']} {hw['arch']} · {hw['cpu_cores']} cores · {hw['ram_gb']} GB RAM · {hw['gpu_name']}\n"
                f"Preset ({rec['intent_label']}): Fast = {rec['fast_model']} | Deep = {rec['deep_think_model']} | "
                f"Context = {rec['recommended_ctx']} tok | Temp = {rec['temperature']} (saved to {saved.name})"
            )
            self._hw_summary_var.set(msg)
            ov = hardware_advisor.check_overnight_readiness()
            rec["overnight_status"] = ov["status"]
            hardware_advisor.save_initial_setup(rec)
            badge = "🟢 Overnight Ready" if ov["status"] == "green" else "🟡 May pause on sleep"
            self._ov_status_var.set(f"{badge}: {ov['headline']} — {ov['os_gui_path']}")
            self._ov_status_lbl.configure(fg="#16a34a" if ov["status"] == "green" else "#ca8a04")
            if ov.get("fix_supported") and ov["status"] != "green":
                self._ov_fix_btn.pack(side="right", padx=(4, 0), before=self._ov_open_btn)
            else:
                self._ov_fix_btn.pack_forget()
            self._record_notif(f"Hardware verified ({hw['ram_gb']} GB RAM): {rec['default_model']} @ {rec['recommended_ctx']} ctx | {badge}", "DONE")
        except Exception as exc:
            self._hw_summary_var.set(f"Hardware scan failed: {exc}")
            self._record_notif(f"Hardware scan failed: {exc}", "ERROR")

    def _run_overnight_fix(self) -> None:
        try:
            import hardware_advisor
            res = hardware_advisor.apply_overnight_fix()
            ov = res.get("readiness") or hardware_advisor.check_overnight_readiness()
            badge = "🟢 Overnight Ready" if ov["status"] == "green" else "🟡 May pause on sleep"
            self._ov_status_var.set(f"{badge}: {res.get('message', ov['headline'])}")
            self._ov_status_lbl.configure(fg="#16a34a" if ov["status"] == "green" else "#ca8a04")
            if ov["status"] == "green":
                self._ov_fix_btn.pack_forget()
            self._record_notif(res.get("message", "Updated sleep setting"), "DONE" if res.get("ok") else "INFO")
        except Exception as exc:
            msg = f"Could not fix auto-sleep: {exc}"
            self._append_log(msg)
            self._record_notif(msg, "ERROR")

    def _open_power_settings(self) -> None:
        try:
            import hardware_advisor
            res = hardware_advisor.open_power_settings()
            msg = res.get("message", "Opened Power Settings")
            self._append_log(msg)
            self._record_notif(msg, "INFO")
        except Exception as exc:
            msg = f"Could not open Power Settings: {exc}"
            self._append_log(msg)
            self._record_notif(msg, "ERROR")

    def _show_notifications(self) -> None:
        win = tk.Toplevel(self.root)
        win.title("Notification & Activity History")
        win.geometry("540x360")
        win.configure(bg=BG)
        tk.Label(win, text="Notification & Install Activity", bg=BG, fg=FG, font=("Sans", 11, "bold")).pack(anchor="w", padx=12, pady=(10, 4))
        box = tk.Text(win, bg=SURFACE, fg=FG, relief="flat", font=("Monospace", 9), wrap="word")
        box.pack(fill="both", expand=True, padx=12, pady=(0, 8))
        if not self._notif_history:
            box.insert("end", "No notifications recorded yet.\n")
        else:
            for ts, lvl, msg in self._notif_history:
                box.insert("end", f"[{ts}] [{lvl}] {msg}\n")
        box.configure(state="disabled")
        bar = tk.Frame(win, bg=BG)
        bar.pack(fill="x", padx=12, pady=(0, 10))
        def _clear():
            self._notif_history.clear()
            self._notif_btn_var.set("Notifications (0)")
            win.destroy()
        tk.Button(bar, text="Clear History", command=_clear, bg=SURFACE, fg=FG, relief="flat", padx=10, pady=4).pack(side="left")
        tk.Button(bar, text="Close", command=win.destroy, bg=ACCENT, fg="#ffffff", relief="flat", padx=12, pady=4).pack(side="right")

    def _set_progress(self, pct: float, status: str) -> None:
        def _do() -> None:
            self.progress["value"] = max(0.0, min(100.0, pct))
            self.pct_var.set(f"{int(round(pct))}%")
            self.status_var.set(status)
            lvl = "DONE" if pct >= 100 else "INFO"
            self._record_notif(status, lvl)

        self.root.after(0, _do)

    def _refresh_header_version(self) -> None:
        """Re-read VERSION from disk and dynamically refresh window title, header, and version pill."""
        ver = updater.get_current_version()
        if hasattr(self, "header_title_lbl"):
            self.header_title_lbl.config(text=f"Gemma Studio Updater · v{ver}")
        if hasattr(self, "header_ver_pill"):
            self.header_ver_pill.config(text=f"v{ver}")
        try:
            self.root.title(f"Gemma Studio Updater — v{ver}")
        except Exception:
            pass

    def _finish_ui(self, ok: bool, msg: str) -> None:
        def _do() -> None:
            self._busy = False
            if ok:
                self._refresh_header_version()
                self._set_progress(100.0, msg)
                self.launch_btn.pack(side="right", padx=(0, 8))
            else:
                self.status_var.set(msg)
                self._record_notif(msg, "ERROR")
                self.action_btn.configure(state="normal")
            self.close_btn.configure(state="normal")

        self.root.after(0, _do)

    def _start_local_install(self) -> None:
        if self._busy:
            return
        self._busy = True
        self.action_btn.configure(state="disabled")
        self.close_btn.configure(state="disabled")

        flags = ["--cli"]
        if self.var_desktop_icon.get():
            flags.append("--desktop-icon")
        if self.var_updater_icon.get():
            flags.append("--updater-icon")
        if self.var_tune.get():
            flags.append("--tune-ollama")
        if self.var_tailscale.get():
            flags.append("--tailscale")
        if self.var_clean_venv.get():
            flags.append("--clean-venv")

        def _worker() -> None:
            self._set_progress(5, "Starting installer…")
            self._append_log(f"Running: {INSTALL_CORE.name} {' '.join(flags)}")
            try:
                env = {**os.environ, "GEMMA_GUI_INSTALL": "1"}
                proc = subprocess.Popen(
                    ["bash", str(INSTALL_CORE), *flags],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                    env=env,
                )
                assert proc.stdout is not None
                for raw in proc.stdout:
                    line = raw.rstrip("\n")
                    self._append_log(line)
                    if "GNOME dialog" in line:
                        self._set_progress(96.0, "Enter your password in the GNOME popup dialog…")
                    m = STEP_RE.search(line)
                    if m:
                        cur, tot, desc = int(m.group(1)), int(m.group(2)), m.group(3).strip()
                        self._set_progress(min(95.0, (cur / max(1, tot)) * 90.0), f"[{cur}/{tot}] {desc}")
                rc = proc.wait()
                if rc == 0:
                    done_msg = (
                        f"✓ Updated to Gemma Studio v{NEW_VERSION}!"
                        if IS_LOCAL_UPDATE
                        else f"✓ Gemma Studio v{NEW_VERSION} installed!"
                    )
                    self._finish_ui(True, done_msg)
                else:
                    self._finish_ui(False, f"Installer exited with code {rc}. See log above.")
            except Exception as exc:
                self._append_log(f"ERROR: {exc}")
                self._finish_ui(False, f"Error: {exc}")

        threading.Thread(target=_worker, daemon=True).start()

    def _check_online(self) -> None:
        if self._busy:
            return
        url = (self.feed_var.get() or "").strip() or updater.DEFAULT_FEED_URL
        self.feed_var.set(url)
        updater.save_update_config(url)
        self.check_btn.configure(state="disabled")
        self._set_progress(15, "Checking online update feed…")

        def _worker() -> None:
            res = updater.check_for_updates(url)
            self._online_info = res

            def _ui() -> None:
                self.check_btn.configure(state="normal")
                if not res.get("ok"):
                    self._set_progress(0, "Update check failed.")
                    self.release_lbl.configure(text=f"Error: {res.get('error', 'Unknown error')}", fg=ERR)
                    self.action_btn.configure(state="disabled")
                    return
                if res.get("update_available"):
                    self._set_progress(25, f"Update v{res['latest_version']} ready to download!")
                    notes = (res.get("notes") or "").strip()
                    summary = f"✦ New version v{res['latest_version']} available (installed: v{res['current_version']})."
                    if notes:
                        summary += f"\n{notes[:260]}"
                    self.release_lbl.configure(text=summary, fg=GREEN)
                    self.action_btn.configure(state="normal")
                else:
                    self._set_progress(100 if res.get("configured") else 0, res.get("message", "Up to date."))
                    self.release_lbl.configure(text=res.get("message", "Up to date."), fg=MUTED)
                    self.action_btn.configure(state="disabled")
                self._append_log(res.get("message") or res.get("error") or "")

            self.root.after(0, _ui)

        threading.Thread(target=_worker, daemon=True).start()

    def _apply_online_update(self) -> None:
        if self._busy:
            self._append_log("An update is already running — please wait.")
            return
        if not self._online_info.get("download_url"):
            self._append_log("Click 'Check Online' first — no newer release is staged yet.")
            return
        self._busy = True
        self.action_btn.configure(state="disabled")
        self.close_btn.configure(state="disabled")

        def _worker() -> None:
            res = updater.download_and_apply_update(
                self._online_info["download_url"],
                expected_sha256=self._online_info.get("sha256", ""),
                extra_flags=["--desktop-icon", "--updater-icon"],
                log_cb=self._append_log,
                progress_cb=lambda p: self._set_progress(p, "Downloading & applying update…"),
            )
            if res.get("ok"):
                self._finish_ui(True, f"✓ Updated to Gemma Studio v{res.get('new_version', '')}!")
            else:
                self._finish_ui(False, f"Update failed: {res.get('error', 'Unknown error')}")

        threading.Thread(target=_worker, daemon=True).start()

    def _download_bench_zip(self) -> None:
        if self._busy:
            self._append_log("Another download/install is currently running — please wait.")
            return
        self._busy = True
        self.bench_btn.configure(state="disabled")
        self._set_progress(10, "Looking up latest Gemma Bench release…")

        def _lookup() -> None:
            info = updater.find_latest_bench_asset()
            def _prompt() -> None:
                if not info.get("ok"):
                    self._busy = False
                    self.bench_btn.configure(state="normal")
                    msg = f"Could not find Gemma Bench release: {info.get('error', 'Unknown error')}"
                    self._append_log(msg)
                    self._set_progress(0, "Gemma Bench lookup failed.")
                    return
                default_name = info.get("asset_name") or "gemma-bench-latest.zip"
                dest = filedialog.asksaveasfilename(
                    parent=self.root,
                    title="Save Gemma Bench .zip (e.g. Downloads or Ventoy USB)",
                    initialfile=default_name,
                    defaultextension=".zip",
                    filetypes=[("Zip Archive", "*.zip")],
                )
                if not dest:
                    self._busy = False
                    self.bench_btn.configure(state="normal")
                    self._set_progress(0, "Gemma Bench download canceled.")
                    return
                def _dl() -> None:
                    res = updater.download_latest_bench(
                        Path(dest),
                        asset_info=info,
                        log_cb=self._append_log,
                        progress_cb=lambda p: self._set_progress(p, "Downloading Gemma Bench…"),
                    )
                    def _done() -> None:
                        self._busy = False
                        self.bench_btn.configure(state="normal")
                        if res.get("ok"):
                            self._set_progress(100, f"✓ Saved {Path(dest).name}")
                        else:
                            self._set_progress(0, f"Gemma Bench download failed: {res.get('error', '')}")
                            self._append_log(f"Error: {res.get('error', 'Unknown error')}")
                    self.root.after(0, _done)
                threading.Thread(target=_dl, daemon=True).start()
            self.root.after(0, _prompt)

        threading.Thread(target=_lookup, daemon=True).start()

    def _copy_diagnostics(self) -> None:
        if not updater or not hasattr(updater, "collect_diagnostics"):
            self._append_log("Diagnostics helper unavailable.")
            return
        text = updater.collect_diagnostics()
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.root.update_idletasks()
            self._append_log("✓ Diagnostics copied to clipboard.")
        except Exception as exc:
            self._append_log(f"Diagnostics (clipboard unavailable: {exc}):\n{text}")

    def _rollback_last_update(self) -> None:
        if not updater or not updater.has_rollback_backup():
            self._append_log("No previous-version backup (app.prev) found.")
            return
        ver = updater.get_rollback_version()
        if not messagebox.askyesno(
            "Roll Back Update",
            f"Restore Gemma Studio back to v{ver}?\n\nYour chats, models, and settings will be preserved.",
            parent=self.root,
        ):
            return
        res = updater.rollback_last_update(log_cb=lambda m: self.root.after(0, self._append_log, m))
        if res.get("ok"):
            self.status_var.set(f"Rolled back to v{res.get('restored_version')}. Restart Gemma Studio.")
            self.rollback_btn.configure(state="disabled", text="↩ Roll Back")
        else:
            messagebox.showerror("Rollback Failed", res.get("error", "Unknown error"), parent=self.root)

    def _pick_local_zip(self) -> None:
        if self._busy:
            return
        chosen = filedialog.askopenfilename(
            title="Select Gemma Studio .zip Update Package",
            filetypes=[("ZIP archives", "*.zip"), ("All files", "*.*")],
        )
        if not chosen:
            return
        self._busy = True
        self.action_btn.configure(state="disabled")
        self.close_btn.configure(state="disabled")

        def _worker() -> None:
            self._set_progress(20, f"Applying local package {Path(chosen).name}…")
            res = updater.apply_zip_update(
                Path(chosen),
                extra_flags=["--desktop-icon", "--updater-icon"],
                log_cb=self._append_log,
            )
            if res.get("ok"):
                self._finish_ui(True, f"✓ Updated to Gemma Studio v{res.get('new_version', '')}!")
            else:
                self._finish_ui(False, f"Update failed: {res.get('error', 'Unknown error')}")

        threading.Thread(target=_worker, daemon=True).start()

    def _launch_app(self) -> None:
        launcher = Path.home() / ".local" / "bin" / "gemma-studio"
        if launcher.is_file():
            subprocess.Popen([str(launcher)], start_new_session=True)
        self.root.destroy()


def main() -> None:
    wm_class = "gemma-studio-updater" if (IS_STANDALONE_UPDATER or IS_LOCAL_UPDATE) else "gemma-studio-installer"
    root = tk.Tk(className=wm_class)
    InstallerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
