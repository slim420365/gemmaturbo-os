#!/usr/bin/env python3
"""GemmaTurbo OS v4.3.4 / Gemma Suite v10.9.0 — Dual-Screen Bottom Control Deck Server.

Serves thor_bottom_deck.html + thor_themes.css on 127.0.0.1:8428 backed by unified
~/.config/gemma-thor/config.json (schema v2) with Adreno 740 telemetry, OLED 40/60/120 FPS
pacing, 3-tier FEX/Box64 control, Engine Auto-Presets, Smart Dock AC detection,
Active-Game Safety Guard, and 2-second RAM-flush handoff.
"""
from __future__ import annotations

import glob
import http.server
import importlib.util
import json
import os
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
NODE_DIR = BASE.parent
SWITCHER = NODE_DIR / "gemma-node-mode-switch.sh"
CFG_DIR = Path.home() / ".config" / "gemma-thor"
STUDIO_URL = os.environ.get("GEMMA_STUDIO_URL", "http://127.0.0.1:8420")
PORT = int(os.environ.get("THOR_DECK_PORT", "8428"))

_spec = importlib.util.spec_from_file_location("thor_config", str(BASE / "thor-config.py"))
thor_config = importlib.util.module_from_spec(_spec)  # type: ignore[arg-type]
_spec.loader.exec_module(thor_config)  # type: ignore[union-attr]
_fspec = importlib.util.spec_from_file_location("thor_fan_control", str(BASE / "thor-fan-control.py"))
thor_fan = importlib.util.module_from_spec(_fspec)  # type: ignore[arg-type]
_fspec.loader.exec_module(thor_fan)  # type: ignore[union-attr]
_pspec = importlib.util.spec_from_file_location("thor_power_manager", str(BASE / "thor-power-manager.py"))
thor_power = importlib.util.module_from_spec(_pspec)  # type: ignore[arg-type]
_pspec.loader.exec_module(thor_power)  # type: ignore[union-attr]

VALID_THEMES = list(thor_config.VALID_THEMES)


def _read_text(p: Path, default: str = "") -> str:
    try:
        return p.read_text(encoding="utf-8").strip()
    except Exception:
        return default


def set_theme(theme: str) -> str:
    sync_script = BASE / "thor-sync-theme.py"
    if sync_script.is_file():
        subprocess.run(["python3", str(sync_script), theme], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return theme if theme in VALID_THEMES else "obsidian"
    t = theme if theme in VALID_THEMES else "obsidian"
    thor_config.set_key("theme", t)
    return t


def _proc_on(name: str) -> bool:
    r = subprocess.run(["pgrep", "-f", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return r.returncode == 0


def detect_active_game() -> str:
    """Detect whether a Steam/Gamescope/FEX/Proton game is currently active."""
    override = os.environ.get("THOR_MOCK_ACTIVE_GAME", "").strip()
    if override:
        return override
    for proc, label in (
        ("gamescope", "Gamescope Session"),
        ("FEXInterpreter", "FEX-Emu Game"),
        ("wine64-preloader", "Proton / Wine Game"),
        ("box64", "Box64 Game"),
    ):
        if _proc_on(proc):
            return label
    return ""


def read_gpu_status() -> tuple[str, int | None]:
    for pat in ("/sys/class/kgsl/kgsl-3d0/devfreq", "/sys/class/devfreq/*gpu*", "/sys/class/devfreq/*kgsl*", "/sys/class/devfreq/*adreno*"):
        for d in glob.glob(pat):
            dp = Path(d)
            gov = _read_text(dp / "governor")
            if gov:
                cur_raw = _read_text(dp / "cur_freq")
                mhz = int(int(cur_raw) / 1_000_000) if cur_raw.isdigit() else None
                return gov, mhz
    return "adaptive", None



def detect_usb_fast_lane() -> tuple[bool, str]:
    try:
        out = subprocess.check_output(["ip", "-4", "addr", "show", "dev", "usb0"], text=True, stderr=subprocess.DEVNULL, timeout=1)
        if "10.77.0.2" in out:
            return True, "10.77.0.2"
    except Exception:
        pass
    return False, ""

def read_ac_online() -> bool:
    for pat in ("/sys/class/power_supply/AC*/online", "/sys/class/power_supply/*usb*/online", "/sys/class/power_supply/Mains*/online"):
        for p in glob.glob(pat):
            if _read_text(Path(p)) == "1":
                return True
    return False


def read_telemetry() -> dict:
    cfg = thor_config.load_config()
    disp = cfg.get("display", {})
    decky = cfg.get("decky", {})
    ctrl = cfg.get("controls", {})

    fan_st = thor_fan.get_status()
    pwr_st = thor_power.get_status()
    cpu_temp = fan_st["cpu_temp_c"]
    avg_temp = fan_st["avg_temp_c"]
    fan_rpm = fan_st["fan_rpm"]

    mem = {}
    for line in _read_text(Path("/proc/meminfo")).splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1].isdigit():
            mem[parts[0].rstrip(":")] = int(parts[1])
    ram_total = mem.get("MemTotal", 0) / 1048576.0
    ram_avail = mem.get("MemAvailable", 0) / 1048576.0
    ram_used = max(0.0, ram_total - ram_avail)
    swap_total = mem.get("SwapTotal", 0) / 1048576.0
    swap_free = mem.get("SwapFree", 0) / 1048576.0

    bat_pct = None
    charging = False
    ps_root = Path("/sys/class/power_supply")
    for ps in ps_root.iterdir() if ps_root.is_dir() else []:
        cap = _read_text(ps / "capacity")
        if cap.isdigit():
            bat_pct = int(cap)
        st = _read_text(ps / "status")
        if st.lower() in ("charging", "full"):
            charging = True

    ac_online = charging or read_ac_online()
    gov = _read_text(Path("/sys/devices/system/cpu/cpu7/cpufreq/scaling_governor")) or _read_text(Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor")) or "auto"
    gpu_gov, gpu_mhz = read_gpu_status()

    procs = {
        "gemma_node": _proc_on("gemma_node_agent.py"),
        "ollama": _proc_on("ollama"),
        "llama_server": _proc_on("llama-server"),
        "rpc_server": _proc_on("rpc-server"),
    }
    ai_daemons_count = sum(1 for v in procs.values() if v)
    mode = "ai" if ai_daemons_count > 0 else ("turbo" if gov == "performance" else "game")
    active_game = detect_active_game()

    return {
        "os_version": "4.3.4",
        "mode": mode,
        "theme": cfg.get("theme", "obsidian"),
        "themes": VALID_THEMES,
        "cpu_temp_c": cpu_temp,
        "avg_temp_c": avg_temp,
        "fan_rpm": fan_rpm,
        "fan_mode": fan_st["fan_mode"],
        "fan_label": fan_st["fan_label"],
        "fan_pwm_pct": fan_st["fan_pwm_pct"],
        "fan_target_pct": fan_st["fan_target_pct"],
        "fan_hw_writable": fan_st["fan_hw_writable"],
        "fan_safety_override": fan_st["fan_safety_override"],
        "thermal_state": fan_st["thermal_state"],
        "power_profile": pwr_st["power_profile"],
        "power_label": pwr_st["power_label"],
        "power_watts": pwr_st["power_watts"],
        "eta_minutes": pwr_st["eta_minutes"],
        "ram_used_gb": round(ram_used, 2),
        "ram_avail_gb": round(ram_avail, 2),
        "ram_total_gb": round(ram_total, 2),
        "zram_used_gb": round(max(0.0, swap_total - swap_free), 2),
        "zram_total_gb": round(swap_total, 2),
        "battery_pct": bat_pct,
        "charging": charging,
        "ac_online": ac_online,
        "governor": gov,
        "gpu_governor": gpu_gov,
        "gpu_freq_mhz": gpu_mhz,
        "ai_daemons_count": ai_daemons_count,
        "active_game": active_game,
        "usb_fast_lane": detect_usb_fast_lane()[0],
        "usb_fast_lane_ip": detect_usb_fast_lane()[1],
        "ai_big_core_pin": "3-7",
        "ai_vulkan": True,
        "fex_mode": disp.get("fex_mode", "turbo"),
        "fps_cap": int(disp.get("fps_cap", 60)),
        "engine_preset": disp.get("engine_preset", "dx11-standard"),
        "refresh_hz": int(disp.get("refresh_hz", 120)),
        "resolution": disp.get("resolution", "720p"),
        "gamepad_hotkey_enabled": bool(ctrl.get("gamepad_hotkey_enabled", True)),
        "smart_dock_prompt": bool(ctrl.get("smart_dock_prompt", True)),
        "active_game_guard": bool(ctrl.get("active_game_guard", True)),
        "css_loader_backup": bool(decky.get("css_loader_backup", False)),
        "procs": procs,
    }


def run_action(action: str, value: str = "") -> dict:
    ctl = Path(__file__).resolve().parent / "gemmaturbo-ctl.sh"
    if action in ("workstation", "accelerator", "game") and ctl.is_file():
        subprocess.Popen(["sh", str(ctl), action], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"ok": True, "action": action, "engine": "gemmaturbo-v4"}
    if action == "ai":
        cfg = thor_config.load_config()
        guard_on = bool(cfg.get("controls", {}).get("active_game_guard", True))
        active_game = detect_active_game()
        if active_game and guard_on and value not in ("force", "force_close"):
            return {
                "ok": False,
                "needs_confirm": True,
                "active_game": active_game,
                "message": f"{active_game} is still running. Close it before switching to AI Mode?",
            }
        if value == "force_close":
            subprocess.run(["pkill", "-x", "gamescope"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        thor_config.set_key("last_mode", "ai")
        subprocess.Popen(["sh", str(SWITCHER), "ai"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"ok": True, "action": "ai"}
    if action in ("game", "turbo", "steam_return", "toggle"):
        sw_cmd = "steam-return" if action == "steam_return" else action
        if action in ("game", "turbo"):
            thor_config.set_key("last_mode", action)
        subprocess.Popen(["sh", str(SWITCHER), sw_cmd], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"ok": True, "action": action, "ram_flush_ms": 2000}
    if action == "fex":
        v = value if value in thor_config.VALID_FEX_MODES else "turbo"
        thor_config.set_key("display.fex_mode", v)
        thor_config.set_key("display.engine_preset", "custom")
        return {"ok": True, "fex_mode": v}
    if action == "fps_cap":
        try:
            cap = int(value)
        except Exception:
            cap = 60
        cap = cap if cap in thor_config.VALID_FPS_CAPS else 60
        thor_config.set_key("display.fps_cap", cap)
        thor_config.set_key("display.engine_preset", "custom")
        return {"ok": True, "fps_cap": cap}
    if action == "engine_preset":
        if value in thor_config.ENGINE_PRESETS:
            cfg = thor_config.apply_engine_preset(value)
            return {"ok": True, "engine_preset": value, "display": cfg["display"]}
        return {"ok": False, "error": f"unknown engine preset: {value}"}
    if action == "gamepad_hotkey":
        enabled = str(value).lower() in ("1", "true", "on")
        thor_config.set_key("controls.gamepad_hotkey_enabled", enabled)
        return {"ok": True, "gamepad_hotkey_enabled": enabled}
    if action == "res":
        v = value if value in ("540p", "720p", "1080p") else "720p"
        thor_config.set_key("display.resolution", v)
        thor_config.set_key("display.engine_preset", "custom")
        return {"ok": True, "resolution": v}
    if action == "hz":
        v = 60 if str(value) == "60" else 120
        thor_config.set_key("display.refresh_hz", v)
        return {"ok": True, "refresh_hz": v}
    if action == "css_backup":
        enabled = str(value).lower() in ("1", "true", "on")
        thor_config.set_key("decky.css_loader_backup", enabled)
        sync_script = BASE / "thor-sync-theme.py"
        if sync_script.is_file():
            flag = "--css-loader" if enabled else "--no-css-loader"
            subprocess.run(["python3", str(sync_script), flag], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"ok": True, "css_loader_backup": enabled}
    if action == "wizard":
        try:
            payload = json.loads(value) if isinstance(value, str) else value
            cfg = thor_config.load_config()
            if payload.get("theme") in VALID_THEMES:
                cfg["theme"] = payload["theme"]
            if payload.get("default_boot_mode") in ("game", "ai"):
                cfg["default_boot_mode"] = payload["default_boot_mode"]
            if payload.get("model_size") in ("2b", "4b", "7b"):
                cfg["model_size"] = payload["model_size"]
            thor_config.save_config(cfg)
            set_theme(cfg["theme"])
            return {"ok": True, "theme": cfg["theme"]}
        except Exception as e:
            return {"ok": False, "error": str(e)}
    if action == "game_override":
        try:
            payload = json.loads(value) if isinstance(value, str) else value
            app_id = str(payload.get("app_id", "")).strip()
            cfg = thor_config.load_config()
            ov = cfg.get("game_overrides") if isinstance(cfg.get("game_overrides"), dict) else {}
            if app_id:
                if payload.get("clear"):
                    ov.pop(app_id, None)
                else:
                    ov[app_id] = dict(cfg.get("display", {}))
                cfg["game_overrides"] = ov
                thor_config.save_config(cfg)
            return {"ok": True, "overrides": len(ov)}
        except Exception as e:
            return {"ok": False, "error": str(e)}
    if action == "unload_vram":
        try:
            urllib.request.urlopen(urllib.request.Request(f"{STUDIO_URL}/api/egpu/safe-undock", method="POST"), timeout=3)
        except Exception:
            pass
        return {"ok": True}
    if action in ("update", "rollback"):
        snap = BASE / "thor-snapshot-update.sh"
        subprocess.Popen(["sh", str(snap), action], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"ok": True, "action": action}
    if action == "kill_game":
        subprocess.run(["pkill", "-x", "gamescope"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"ok": True}
    if action == "power":
        return thor_power.apply_power_profile(value)
    if action == "update_os":
        subprocess.Popen(["sh", str(BASE / "thor-os-update.sh")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"ok": True, "action": "update_os"}
    if action == "auto_drivers":
        subprocess.Popen(["sh", str(BASE / "thor-auto-drivers.sh")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"ok": True, "action": "auto_drivers"}
    if action == "pkg_install" and value:
        subprocess.Popen(["sh", str(BASE / "thor-auto-drivers.sh"), "--install", value], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"ok": True, "install": value}
    if action == "pkg_remove" and value:
        subprocess.Popen(["sh", str(BASE / "thor-auto-drivers.sh"), "--remove", value], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"ok": True, "remove": value}
    if action == "fan":
        return thor_fan.apply_fan_mode(value)
    if action == "theme":
        return {"ok": True, "theme": set_theme(value)}
    if action == "prompt":
        CFG_DIR.mkdir(parents=True, exist_ok=True)
        (CFG_DIR / "last_bottom_prompt.txt").write_text(value, encoding="utf-8")
        return {"ok": True, "saved": True}
    return {"ok": False, "error": "unknown action"}


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, code: int, body: bytes, ctype: str = "application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path in ("/", "/index.html"):
            self._send(200, (BASE / "thor_bottom_deck.html").read_bytes(), "text/html; charset=utf-8")
        elif path == "/pair":
            import sys as _sys
            _node_parent = str(Path(__file__).resolve().parent.parent)
            if _node_parent not in _sys.path:
                _sys.path.insert(0, _node_parent)
            from gemma_core.keyring import build_station_payload
            from gemma_core.qr_svg import generate_qr_svg
            from gemma_core.thin_client_join import build_join_url, render_pair_qr_card
            st = build_station_payload()
            join_url = build_join_url(st["primary_lan_url"], st["pin"], st.get("handheld_fallback_url", ""), st.get("tailscale_url", ""))
            svg = generate_qr_svg(join_url, module_px=6, quiet=4)
            html = render_pair_qr_card(
                join_url=join_url,
                pin=st["pin"],
                expires_in_sec=st["expires_in_sec"],
                svg_qr=svg,
                title="Thor Mobile Pairing Station · Scan QR",
                subtitle="Meta Quest QR Scanner or iPhone Camera → Auto-Pairs & Installs Thin Client",
            ).encode("utf-8")
            self._send(200, html, "text/html; charset=utf-8")
            return
        elif path == "/accelerator":
            acc_file = Path("/tmp/gemmaturbo-accelerator.json")
            acc = {}
            try:
                if acc_file.is_file():
                    acc = json.loads(acc_file.read_text(encoding="utf-8"))
            except Exception:
                pass
            html = f"""<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="refresh" content="4">
            <title>GemmaTurbo v4.3.4 Clamshell Accelerator</title>
            <style>body{{margin:0;background:#05070c;color:#f1f5f9;font-family:system-ui,sans-serif;padding:20px;display:flex;flex-direction:column;gap:14px}}
            .row{{display:flex;gap:12px;flex-wrap:wrap}}.stat{{background:#111827;border:1px solid #1f2937;border-radius:12px;padding:12px 16px;flex:1;min-width:120px}}
            .lbl{{font-size:11px;color:#94a3b8;text-transform:uppercase}}.val{{font-size:20px;font-weight:700;color:#34d399;margin-top:4px}}
            button{{padding:12px 18px;border-radius:10px;border:none;font-weight:700;cursor:pointer;font-size:14px}}
            .b1{{background:#38bdf8;color:#082f49}}.b2{{background:#1e293b;color:#f1f5f9;border:1px solid #334155}}</style></head><body>
            <h2 style="margin:0">Clamshell Accelerator Active (Lid-Closed Pool)</h2>
            <div class="row">
              <div class="stat"><div class="lbl">RAM Free</div><div class="val">{acc.get("ram_free_gb", "—")} / {acc.get("ram_total_gb", "—")} GB</div></div>
              <div class="stat"><div class="lbl">SoC Temp</div><div class="val">{acc.get("soc_temp_c", "—")} °C</div></div>
              <div class="stat"><div class="lbl">Battery</div><div class="val">{acc.get("battery_pct", "—")}% {"(AC)" if acc.get("on_ac") else ""}</div></div>
            </div>
            <div class="row">
              <button class="b1" onclick="fetch('/api/action',{{method:'POST',body:JSON.stringify({{action:'workstation'}})}})">Switch to Workstation</button>
              <button class="b2" onclick="fetch('/api/action',{{method:'POST',body:JSON.stringify({{action:'game'}})}})">Return to Game Mode</button>
            </div></body></html>""".encode("utf-8")
            self._send(200, html, "text/html; charset=utf-8")
            return
        elif path == "/packages":
            self._send(200, (BASE / "thor_packages.html").read_bytes(), "text/html; charset=utf-8")
        elif path == "/api/packages":
            try:
                out = subprocess.check_output(["sh", str(BASE / "thor-auto-drivers.sh"), "--json"], text=True, timeout=15)
                data = json.loads(out)
            except Exception:
                data = {"pm": "none", "packages": [], "missing": 0}
            log_p = CFG_DIR / "last_update.log"
            data["last_log"] = log_p.read_text(encoding="utf-8", errors="ignore")[-3000:] if log_p.is_file() else ""
            self._send(200, json.dumps(data).encode("utf-8"))
        elif path == "/wizard":
            self._send(200, (BASE / "thor_first_boot_wizard.html").read_bytes(), "text/html; charset=utf-8")
        elif path == "/thor_themes.css":
            self._send(200, (BASE / "thor_themes.css").read_bytes(), "text/css; charset=utf-8")
        elif path == "/api/telemetry":
            self._send(200, json.dumps(read_telemetry()).encode("utf-8"))
        elif path == "/api/debug/export" and _thor_debug is not None:
            raw = _thor_debug.format_export_text(limit=150).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="gemmaturbo-thor-debug.txt"')
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return
        elif path == "/api/debug/status" and _thor_debug is not None:
            self._send(200, json.dumps(_thor_debug.get_debug_status()).encode("utf-8"))
            return
        elif path == "/api/config":
            self._send(200, json.dumps(thor_config.load_config()).encode("utf-8"))
        elif parsed.path == "/api/debug/report" and _thor_debug is not None:
            ln = int(self.headers.get("Content-Length", "0") or "0")
            data = json.loads(self.rfile.read(ln).decode("utf-8") or "{}") if ln else {}
            res = _thor_debug.record_bug_report(
                title=str(data.get("title") or "Thor Bottom Deck Bug"),
                description=str(data.get("description") or ""),
                category=str(data.get("category") or "gemmaturbo-os"),
                severity=str(data.get("severity") or "error"),
                component="gemmaturbo-thor-deck",
            )
            self._send(200, json.dumps(res).encode("utf-8"))
        else:
            self._send(404, b'{"error":"not found"}')

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/action":
            ln = int(self.headers.get("Content-Length", "0") or "0")
            data = json.loads(self.rfile.read(ln).decode("utf-8") or "{}") if ln else {}
            res = run_action(str(data.get("action", "")), str(data.get("value", "")))
            self._send(200, json.dumps(res).encode("utf-8"))
        else:
            self._send(404, b'{"error":"not found"}')



sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    from gemma_core import debug_logger as _thor_debug
    _thor_debug.install_global_hooks("gemmaturbo-thor-deck", "4.3.4")
except Exception:
    _thor_debug = None

if __name__ == "__main__":
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"[ThorDeck v4.3.4] Listening on http://127.0.0.1:{PORT}")
    srv.serve_forever()
