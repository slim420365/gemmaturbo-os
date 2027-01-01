#!/usr/bin/env python3
"""Gemma Studio v10.5.2 — Unified Quick-Ask Spotlight Overlay (Super+Shift+G).

- 100% unified aesthetic chrome matching Gemma Studio & the Updater (3px accent strip, themed header & cards)
- Live-watches ~/.local/share/gemma-studio/theme_prefs.json and repaints EVERY widget instantly when you change themes
- Auto-discovers your installed Ollama Gemma + Cloud Gemini models from /api/models
- Intuitive UX: placeholder hint, 1-click starter chips (Summarize Clipboard, Fix Command, Explain), Clear, Copy & Promote
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path

try:
    import tkinter as tk
except Exception:
    sys.exit(2)

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

try:
    import gemma_studio_theme as theme_mod  # noqa: E402
except Exception:
    theme_mod = None

PORT = int(os.environ.get("GEMMA_STUDIO_PORT", "8420"))
URL = f"http://127.0.0.1:{PORT}"
DATA_DIR = Path(os.environ.get("GEMMA_STUDIO_DATA_DIR", str(Path.home() / ".local" / "share" / "gemma-studio")))
THEME_PREFS = DATA_DIR / "theme_prefs.json"
PLACEHOLDER = "Ask anything… (Enter to send · Esc to close)"


def _get_pal() -> dict[str, str]:
    if theme_mod is not None:
        try:
            return theme_mod.get_tk_palette()
        except Exception:
            pass
    return {
        "label": "Obsidian · Dark",
        "bg": "#0d1017", "surface": "#151924", "surface_2": "#1d2333", "border": "#2b3348",
        "fg": "#e8ecf5", "muted": "#96a1b8", "accent": "#38bdf8", "accent_fg": "#08121c",
        "accent_hover": "#0ea5e9", "green": "#4ade80", "err": "#f87171",
    }


def _pretty_model_name(raw: str) -> str:
    if raw.startswith("gemini:"):
        return "✦ " + raw.replace("gemini:", "").replace("-", " ").title()
    return "⚡ " + raw.replace(":latest", "")


class QuickAskApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.pal = _get_pal()
        self._theme_mtime = THEME_PREFS.stat().st_mtime if THEME_PREFS.is_file() else 0.0
        self._last_prompt = ""
        self._last_answer = ""
        self._last_model = "gemma3-1b:latest"
        self._has_placeholder = True
        self._drag_x = 0
        self._drag_y = 0
        self._model_map: dict[str, str] = {
            "⚡ gemma3-1b": "gemma3-1b:latest",
            "⚡ gemma4-4b": "gemma4-4b:latest",
            "✦ Gemini 3.5 Flash-Lite": "gemini:gemini-3.5-flash-lite",
        }

        self.root.title("Gemma Quick-Ask")
        # Native WM chrome keeps Wayland/X11 keyboard focus working
        # self.root.overrideredirect(False)
        self.root.attributes("-topmost", True)

        w, h = 680, 455
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.root.geometry(f"{w}x{h}+{max(20, (sw - w) // 2)}+{max(40, int(sh * 0.16))}")

        # 0. Top Accent Strip + Unified Titlebar
        self.accent_bar = tk.Frame(root, height=3)
        self.accent_bar.pack(fill="x")

        self.hdr = tk.Frame(root, padx=14, pady=8, highlightthickness=1)
        self.hdr.pack(fill="x")

        self.title_lbl = tk.Label(self.hdr, text="✦ Gemma Quick-Ask", font=("Sans", 10, "bold"), cursor="fleur")
        self.title_lbl.pack(side="left")

        self.theme_pill = tk.Label(self.hdr, text=f"● {self.pal['label']}", font=("Sans", 8, "bold"), padx=8, pady=2, highlightthickness=1)
        self.theme_pill.pack(side="left", padx=(10, 0))

        for widget in (self.hdr, self.title_lbl):
            widget.bind("<Button-1>", self._start_drag)
            widget.bind("<B1-Motion>", self._on_drag)

        self.close_btn = tk.Button(
            self.hdr, text="✕", command=self.root.destroy,
            relief="flat", bd=0, padx=8, pady=2, font=("Sans", 9, "bold"), cursor="hand2",
        )
        self.close_btn.pack(side="right")

        self.model_var = tk.StringVar(value="⚡ gemma3-1b")
        self.model_menu = tk.OptionMenu(self.hdr, self.model_var, *list(self._model_map.keys()))
        self.model_menu.configure(relief="flat", highlightthickness=1, font=("Sans", 8.5), padx=6, pady=2)
        self.model_menu.pack(side="right", padx=(6, 8))

        # 1. Prompt Input Row
        self.inp_frame = tk.Frame(root, padx=14, pady=10)
        self.inp_frame.pack(fill="x")

        self.entry = tk.Entry(self.inp_frame, relief="flat", highlightthickness=1, font=("Sans", 11))
        self.entry.pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 8))
        self.entry.insert(0, PLACEHOLDER)
        self.entry.bind("<FocusIn>", self._clear_placeholder)
        self.entry.bind("<FocusOut>", self._restore_placeholder)
        self.entry.bind("<Key>", self._clear_placeholder)
        self.entry.bind("<Return>", lambda _e: self.ask())
        self.entry.focus_set()

        self.ask_btn = tk.Button(
            self.inp_frame, text="Ask ↵", command=self.ask,
            relief="flat", padx=16, pady=7, font=("Sans", 10, "bold"), cursor="hand2",
        )
        self.ask_btn.pack(side="right")

        # 2. Intuitive Quick Starter Chips
        self.chip_row = tk.Frame(root, padx=14, pady=0)
        self.chip_row.pack(fill="x", pady=(0, 8))
        self.chip_btns: list[tk.Button] = []
        for label, action in (
            ("📋 Summarize Clipboard", self._chip_clipboard),
            ("⚡ Fix Command", lambda: self._chip_prefix("Fix this Linux command and explain why: ")),
            ("💡 Quick Explain", lambda: self._chip_prefix("Explain clearly in 3 sentences: ")),
        ):
            b = tk.Button(self.chip_row, text=label, command=action, relief="flat", bd=0, padx=9, pady=3, font=("Sans", 8.5), cursor="hand2")
            b.pack(side="left", padx=(0, 6))
            self.chip_btns.append(b)

        # 3. Output Area
        self.out_wrap = tk.Frame(root, padx=14, pady=0)
        self.out_wrap.pack(fill="both", expand=True)

        self.out_text = tk.Text(
            self.out_wrap, wrap="word", relief="flat", highlightthickness=1,
            font=("Sans", 10), padx=12, pady=10, state="disabled",
        )
        self.out_text.pack(fill="both", expand=True)

        # 4. Unified Footer
        self.foot = tk.Frame(root, padx=14, pady=9, highlightthickness=1)
        self.foot.pack(fill="x", side="bottom", pady=(10, 0))

        self.status_lbl = tk.Label(self.foot, text="Ready · Esc to close", font=("Sans", 8.5))
        self.status_lbl.pack(side="left")

        self.promote_btn = tk.Button(
            self.foot, text="Open in Studio ↗", command=self.promote, state="disabled",
            relief="flat", padx=11, pady=4, font=("Sans", 9, "bold"), cursor="hand2",
        )
        self.promote_btn.pack(side="right", padx=(6, 0))

        self.copy_btn = tk.Button(
            self.foot, text="Copy", command=self.copy_answer, state="disabled",
            relief="flat", padx=10, pady=4, font=("Sans", 9), cursor="hand2",
        )
        self.copy_btn.pack(side="right", padx=(6, 0))

        self.clear_btn = tk.Button(
            self.foot, text="Clear", command=self.clear_all,
            relief="flat", padx=10, pady=4, font=("Sans", 9), cursor="hand2",
        )
        self.clear_btn.pack(side="right")

        self.root.bind("<Escape>", lambda _e: self.root.destroy())
        self.apply_palette(self.pal)
        self._load_models_async()
        self.root.bind("<FocusIn>", self._sync_theme_once, add="+")

    def apply_palette(self, p: dict[str, str]) -> None:
        self.pal = p
        self.root.configure(bg=p["bg"], highlightbackground=p["accent"], highlightthickness=2)
        self.accent_bar.configure(bg=p["accent"])
        self.hdr.configure(bg=p["surface"], highlightbackground=p["border"])
        self.title_lbl.configure(bg=p["surface"], fg=p["fg"])
        self.theme_pill.configure(bg=p["surface_2"], fg=p["accent"], highlightbackground=p["border"], text=f"● {p['label']}")
        self.close_btn.configure(bg=p["surface_2"], fg=p["fg"], activebackground=p["accent"], activeforeground=p["accent_fg"])
        self.model_menu.configure(
            bg=p["surface_2"], fg=p["fg"], activebackground=p["accent"], activeforeground=p["accent_fg"],
            highlightbackground=p["border"],
        )
        self.model_menu["menu"].configure(bg=p["surface_2"], fg=p["fg"], activebackground=p["accent"], activeforeground=p["accent_fg"])
        self.inp_frame.configure(bg=p["bg"])
        self.entry.configure(
            bg=p["surface"], fg=p["muted"] if self._has_placeholder else p["fg"],
            insertbackground=p["accent"], highlightbackground=p["border"], highlightcolor=p["accent"],
        )
        self.ask_btn.configure(bg=p["accent"], fg=p["accent_fg"], activebackground=p["accent_hover"], activeforeground=p["accent_fg"])
        self.chip_row.configure(bg=p["bg"])
        for b in self.chip_btns:
            b.configure(bg=p["surface_2"], fg=p["fg"], activebackground=p["accent"], activeforeground=p["accent_fg"])
        self.out_wrap.configure(bg=p["bg"])
        self.out_text.configure(bg=p["surface"], fg=p["fg"], highlightbackground=p["border"])
        self.foot.configure(bg=p["surface"], highlightbackground=p["border"])
        self.status_lbl.configure(bg=p["surface"], fg=p["muted"])
        self.promote_btn.configure(bg=p["accent"], fg=p["accent_fg"], activebackground=p["accent_hover"], activeforeground=p["accent_fg"])
        self.copy_btn.configure(bg=p["surface_2"], fg=p["fg"], activebackground=p["border"], activeforeground=p["fg"])
        self.clear_btn.configure(bg=p["surface_2"], fg=p["muted"], activebackground=p["border"], activeforeground=p["fg"])

    def _sync_theme_once(self, _event=None) -> None:
        try:
            mt = THEME_PREFS.stat().st_mtime if THEME_PREFS.is_file() else 0.0
            if mt != self._theme_mtime:
                self._theme_mtime = mt
                self.apply_palette(_get_pal())
        except Exception:
            pass

    def _load_models_async(self) -> None:
        def _fetch() -> None:
            try:
                with urllib.request.urlopen(f"{URL}/api/models", timeout=2.0) as r:
                    data = json.loads(r.read().decode("utf-8"))
                mapping: dict[str, str] = {}
                for m in (data.get("models") or []):
                    name = m.get("name", "")
                    if name:
                        mapping[_pretty_model_name(name)] = name
                if data.get("has_gemini_key"):
                    for cm in (data.get("cloud_models") or []):
                        name = cm.get("name", "")
                        if name:
                            mapping[_pretty_model_name(name)] = name
                if mapping:
                    self.root.after(0, lambda: self._apply_model_choices(mapping))
            except Exception:
                pass
        threading.Thread(target=_fetch, daemon=True).start()

    def _apply_model_choices(self, mapping: dict[str, str]) -> None:
        self._model_map = mapping
        menu = self.model_menu["menu"]
        menu.delete(0, "end")
        keys = list(mapping.keys())
        for k in keys:
            menu.add_command(label=k, command=lambda val=k: self.model_var.set(val))
        if self.model_var.get() not in mapping and keys:
            self.model_var.set(keys[0])

    def _clear_placeholder(self, _ev=None) -> None:
        if self._has_placeholder:
            self.entry.delete(0, "end")
            self.entry.configure(fg=self.pal["fg"])
            self._has_placeholder = False

    def _restore_placeholder(self, _ev=None) -> None:
        if not self.entry.get().strip():
            self._has_placeholder = True
            self.entry.insert(0, PLACEHOLDER)
            self.entry.configure(fg=self.pal["muted"])

    def _chip_prefix(self, prefix: str) -> None:
        self._clear_placeholder()
        self.entry.delete(0, "end")
        self.entry.insert(0, prefix)
        self.entry.focus_set()

    def _chip_clipboard(self) -> None:
        try:
            clip = self.root.clipboard_get().strip()
        except Exception:
            clip = ""
        if not clip:
            self.status_lbl.configure(text="Clipboard is empty")
            return
        self._clear_placeholder()
        self.entry.delete(0, "end")
        self.entry.insert(0, f"Summarize this concisely:\n{clip[:1500]}")
        self.ask()

    def _start_drag(self, ev) -> None:
        self._drag_x = ev.x_root - self.root.winfo_x()
        self._drag_y = ev.y_root - self.root.winfo_y()

    def _on_drag(self, ev) -> None:
        self.root.geometry(f"+{ev.x_root - self._drag_x}+{ev.y_root - self._drag_y}")

    def _set_output(self, text: str) -> None:
        self.out_text.configure(state="normal")
        self.out_text.delete("1.0", "end")
        self.out_text.insert("1.0", text)
        self.out_text.configure(state="disabled")

    def clear_all(self) -> None:
        self._last_prompt = ""
        self._last_answer = ""
        self._set_output("")
        self.entry.delete(0, "end")
        self._restore_placeholder()
        self.copy_btn.configure(state="disabled")
        self.promote_btn.configure(state="disabled")
        self.status_lbl.configure(text="Cleared · Esc to close")

    def ask(self) -> None:
        if self._has_placeholder:
            return
        q = self.entry.get().strip()
        if not q:
            return
        label = self.model_var.get()
        model = self._model_map.get(label, "gemma3-1b:latest")
        self._last_prompt = q
        self._last_model = model
        self._last_answer = ""
        self.ask_btn.configure(state="disabled")
        self.copy_btn.configure(state="disabled")
        self.promote_btn.configure(state="disabled")
        self.status_lbl.configure(text=f"Thinking on {label}…")
        self._set_output("Thinking…")

        def _worker() -> None:
            try:
                body = json.dumps({"prompt": q, "model": model}).encode("utf-8")
                req = urllib.request.Request(f"{URL}/api/quickask", data=body, headers={"Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(req, timeout=90) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                ans = data.get("answer") or "(empty response)"
                used = data.get("model") or model
                self._last_answer = ans
                self._last_model = used
                self.root.after(0, lambda: self._on_done(ans, used))
            except Exception as exc:
                self.root.after(0, lambda: self._on_err(str(exc)))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_done(self, ans: str, used: str) -> None:
        self._set_output(ans)
        self.status_lbl.configure(text=f"Answered by {_pretty_model_name(used)}")
        self.ask_btn.configure(state="normal")
        self.copy_btn.configure(state="normal")
        self.promote_btn.configure(state="normal")

    def _on_err(self, err: str) -> None:
        self._set_output(f"Could not reach Gemma Studio backend:\n{err}\n\nMake sure Gemma Studio service is running.")
        self.status_lbl.configure(text="Backend offline")
        self.ask_btn.configure(state="normal")

    def copy_answer(self) -> None:
        if not self._last_answer:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(self._last_answer)
        self.status_lbl.configure(text="Copied to clipboard!")

    def promote(self) -> None:
        if not self._last_prompt:
            return
        try:
            body = json.dumps({"prompt": self._last_prompt, "answer": self._last_answer, "model": self._last_model}).encode("utf-8")
            req = urllib.request.Request(f"{URL}/api/quickask/promote", data=body, headers={"Content-Type": "application/json"}, method="POST")
            urllib.request.urlopen(req, timeout=10).close()
            launcher = Path.home() / ".local" / "bin" / "gemma-studio"
            if launcher.is_file():
                subprocess.Popen([str(launcher)], start_new_session=True)
            self.root.destroy()
        except Exception as exc:
            self.status_lbl.configure(text=f"Promote failed: {exc}")


def main() -> int:
    root = tk.Tk(className="gemma-studio-quickask")
    QuickAskApp(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
