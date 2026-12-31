#!/usr/bin/env python3
"""GemmaTurbo OS v3.0.0 — Unified ~/.config/gemma-thor/config.json Manager (Schema v2).

Consolidates display/OLED pacing, 3-tier FEX/Box64 mode (turbo/half-tso/safe),
engine auto-presets (indie-2d, dx11-standard, unreal-4-5, dx12-heavy), fan/power,
gamepad hotkey, smart dock prompt, and active-game safety guard into one atomic file.
"""
from __future__ import annotations

import copy
import json
import os
import shlex
import sys
import tempfile
from pathlib import Path
from typing import Any

CFG_DIR = Path(os.environ.get("GEMMA_THOR_CFG_DIR", str(Path.home() / ".config" / "gemma-thor")))
CFG_FILE = CFG_DIR / "config.json"

VALID_THEMES = (
    "obsidian", "light", "caliber-steel", "caliber-blueprint", "caliber-paper",
    "hacker-terminal", "hacker-red", "fedora", "super-famicom", "sunset",
    "cyber-gold", "arctic-violet", "cyberpunk-2099", "neon-tokyo", "matcha-zen",
    "parchment-ink", "graph-paper", "bubblegum-pop",
)

VALID_FEX_MODES = ("turbo", "half-tso", "safe")
VALID_FPS_CAPS = (40, 60, 120)
VALID_PRESENT_MODES = ("mailbox", "fifo")

ENGINE_PRESETS: dict[str, dict[str, Any]] = {
    "indie-2d": {"resolution": "1080p", "refresh_hz": 120, "fps_cap": 120, "fex_mode": "turbo"},
    "dx11-standard": {"resolution": "720p", "refresh_hz": 120, "fps_cap": 60, "fex_mode": "turbo"},
    "unreal-4-5": {"resolution": "720p", "refresh_hz": 120, "fps_cap": 40, "fex_mode": "half-tso"},
    "dx12-heavy": {"resolution": "540p", "refresh_hz": 120, "fps_cap": 40, "fex_mode": "half-tso"},
}

DEFAULTS: dict[str, Any] = {
    "schema_version": 2,
    "theme": "obsidian",
    "default_boot_mode": "game",
    "auto_boot_seconds": 3,
    "last_mode": "game",
    "model_size": "4b",
    "display": {
        "resolution": "720p",
        "refresh_hz": 120,
        "fps_cap": 60,
        "fex_mode": "turbo",
        "engine_preset": "dx11-standard",
        "present_mode": "mailbox",
        "clean_ld_preload": False,
    },
    "controls": {
        "gamepad_hotkey_enabled": True,
        "smart_dock_prompt": True,
        "active_game_guard": True,
    },
    "decky": {
        "enabled": True,
        "css_loader_backup": False,
    },
    "fan": {
        "mode": "smart",
    },
    "power": {
        "profile": "balanced",
    },
    "mangohud": {
        "enabled": True,
    },
    "game_overrides": {},
}


def _deep_merge(base: dict[str, Any], over: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def _read_text(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def _read_json(p: Path) -> dict[str, Any]:
    try:
        val = json.loads(p.read_text(encoding="utf-8"))
        return val if isinstance(val, dict) else {}
    except Exception:
        return {}


def _atomic_write(data: dict[str, Any]) -> None:
    CFG_DIR.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".config_", suffix=".json", dir=str(CFG_DIR))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
            f.write("\n")
        os.replace(tmp_name, CFG_FILE)
    finally:
        if os.path.exists(tmp_name):
            try:
                os.unlink(tmp_name)
            except OSError:
                pass


def _migrate_legacy() -> dict[str, Any]:
    cfg = copy.deepcopy(DEFAULTS)
    theme_j = _read_json(CFG_DIR / "theme.json")
    if theme_j.get("theme") in VALID_THEMES:
        cfg["theme"] = theme_j["theme"]
    decky_j = _read_json(CFG_DIR / "decky.json")
    if isinstance(decky_j.get("enabled"), bool):
        cfg["decky"]["enabled"] = decky_j["enabled"]
    if isinstance(decky_j.get("css_loader_backup"), bool):
        cfg["decky"]["css_loader_backup"] = decky_j["css_loader_backup"]
    res = _read_text(CFG_DIR / "resolution")
    if res in ("540p", "720p", "1080p"):
        cfg["display"]["resolution"] = res
    hz = _read_text(CFG_DIR / "refresh_hz")
    if hz in ("60", "120"):
        cfg["display"]["refresh_hz"] = int(hz)
    fex = _read_text(CFG_DIR / "fex_mode")
    if fex == "safe":
        cfg["display"]["fex_mode"] = "safe"
    elif fex == "half-tso":
        cfg["display"]["fex_mode"] = "half-tso"
    elif fex in ("fast", "turbo"):
        cfg["display"]["fex_mode"] = "turbo"
    lm = _read_text(CFG_DIR / "last_mode")
    if lm in ("game", "turbo", "ai"):
        cfg["last_mode"] = lm
    gov = _read_json(CFG_DIR / "game_overrides.json")
    if gov:
        cfg["game_overrides"] = gov
    return cfg


def load_config() -> dict[str, Any]:
    if CFG_FILE.is_file():
        raw = _read_json(CFG_FILE)
        merged = _deep_merge(DEFAULTS, raw)
        # Migrate legacy "fast" -> "turbo"
        if merged["display"].get("fex_mode") == "fast":
            merged["display"]["fex_mode"] = "turbo"
        merged["schema_version"] = 2
        return merged
    cfg = _migrate_legacy()
    save_config(cfg)
    return cfg


def save_config(cfg: dict[str, Any]) -> dict[str, Any]:
    merged = _deep_merge(DEFAULTS, cfg)
    merged["schema_version"] = 2
    if merged["theme"] not in VALID_THEMES:
        merged["theme"] = "obsidian"
    if merged["display"]["resolution"] not in ("540p", "720p", "1080p"):
        merged["display"]["resolution"] = "720p"
    merged["display"]["refresh_hz"] = 60 if str(merged["display"]["refresh_hz"]) == "60" else 120
    try:
        cap = int(merged["display"].get("fps_cap", 60))
    except Exception:
        cap = 60
    merged["display"]["fps_cap"] = cap if cap in VALID_FPS_CAPS else 60
    fex = str(merged["display"].get("fex_mode", "turbo"))
    if fex == "fast":
        fex = "turbo"
    merged["display"]["fex_mode"] = fex if fex in VALID_FEX_MODES else "turbo"
    ep = str(merged["display"].get("engine_preset", "dx11-standard"))
    merged["display"]["engine_preset"] = ep if (ep in ENGINE_PRESETS or ep == "custom") else "custom"
    pm = str(merged["display"].get("present_mode", "mailbox"))
    merged["display"]["present_mode"] = pm if pm in VALID_PRESENT_MODES else "mailbox"
    merged["display"]["clean_ld_preload"] = bool(merged["display"].get("clean_ld_preload", False))
    merged["default_boot_mode"] = "ai" if merged["default_boot_mode"] == "ai" else "game"
    if merged["power"]["profile"] not in ("eco", "balanced", "performance"):
        merged["power"]["profile"] = "balanced"
    if merged["fan"]["mode"] not in ("whisper", "smart", "max_cool"):
        merged["fan"]["mode"] = "smart"
    if merged["model_size"] not in ("2b", "4b", "7b"):
        merged["model_size"] = "4b"
    try:
        merged["auto_boot_seconds"] = max(0, min(30, int(merged["auto_boot_seconds"])))
    except Exception:
        merged["auto_boot_seconds"] = 3
    for k in ("gamepad_hotkey_enabled", "smart_dock_prompt", "active_game_guard"):
        merged["controls"][k] = bool(merged["controls"].get(k, True))
    _atomic_write(merged)
    return merged


def apply_engine_preset(name: str) -> dict[str, Any]:
    if name not in ENGINE_PRESETS:
        raise ValueError(f"Unknown engine preset: {name}")
    cfg = load_config()
    cfg["display"].update(ENGINE_PRESETS[name])
    cfg["display"]["engine_preset"] = name
    return save_config(cfg)


def get_key(dotted: str, default: Any = None) -> Any:
    cur: Any = load_config()
    for part in dotted.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return default
    return cur


def set_key(dotted: str, value: Any) -> dict[str, Any]:
    cfg = load_config()
    parts = dotted.split(".")
    cur = cfg
    for part in parts[:-1]:
        if not isinstance(cur.get(part), dict):
            cur[part] = {}
        cur = cur[part]
    cur[parts[-1]] = value
    return save_config(cfg)


def _parse_cli_val(raw: str) -> Any:
    low = raw.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if raw.isdigit():
        return int(raw)
    if raw.startswith("{") or raw.startswith("["):
        try:
            return json.loads(raw)
        except Exception:
            pass
    return raw


def _main(argv: list[str]) -> int:
    if not argv or argv[0] in ("dump", "show"):
        print(json.dumps(load_config(), indent=2))
        return 0
    cmd = argv[0]
    if cmd == "migrate":
        cfg = load_config()
        print(json.dumps(cfg, indent=2))
        return 0
    if cmd == "get" and len(argv) >= 2:
        default = argv[2] if len(argv) >= 3 else ""
        val = get_key(argv[1], default)
        if isinstance(val, bool):
            print("true" if val else "false")
        elif isinstance(val, (dict, list)):
            print(json.dumps(val))
        else:
            print(val)
        return 0
    if cmd == "set" and len(argv) >= 3:
        cfg = set_key(argv[1], _parse_cli_val(argv[2]))
        print(json.dumps(cfg))
        return 0
    if cmd == "apply-engine-preset" and len(argv) >= 2:
        cfg = apply_engine_preset(argv[1])
        print(json.dumps(cfg))
        return 0
    if cmd == "env":
        cfg = load_config()
        disp = cfg["display"]
        res = disp["resolution"]
        hz = disp["refresh_hz"]
        fps_cap = disp.get("fps_cap", 60)
        fex = disp["fex_mode"]
        ep = disp.get("engine_preset", "dx11-standard")
        pm = disp.get("present_mode", "mailbox")
        clean_ld = "1" if disp.get("clean_ld_preload", False) else "0"
        app_id = argv[1] if len(argv) >= 2 else os.environ.get("SteamAppId") or os.environ.get("SteamGameId") or ""
        if app_id and isinstance(cfg.get("game_overrides"), dict):
            ov = cfg["game_overrides"].get(str(app_id))
            if isinstance(ov, dict):
                res = ov.get("resolution") or res
                hz = ov.get("refresh_hz") or hz
                fps_cap = ov.get("fps_cap") or fps_cap
                fex = ov.get("fex_mode") or fex
                ep = ov.get("engine_preset") or ep
        print(f"PRESET={shlex.quote(str(res))}")
        print(f"HZ={shlex.quote(str(hz))}")
        print(f"FPS_CAP={shlex.quote(str(fps_cap))}")
        print(f"FEX_MODE={shlex.quote(str(fex))}")
        print(f"ENGINE_PRESET={shlex.quote(str(ep))}")
        print(f"PRESENT_MODE={shlex.quote(str(pm))}")
        print(f"CLEAN_LD_PRELOAD={shlex.quote(clean_ld)}")
        print(f"MANGOHUD_ENABLED={shlex.quote('1' if cfg['mangohud']['enabled'] else '0')}")
        return 0
    if cmd == "game-override" and len(argv) >= 2:
        app_id = str(argv[1]).strip()
        clear = "--clear" in argv[2:]
        cfg = load_config()
        ov = cfg.get("game_overrides") if isinstance(cfg.get("game_overrides"), dict) else {}
        if clear:
            ov.pop(app_id, None)
        else:
            ov[app_id] = dict(cfg["display"])
        cfg["game_overrides"] = ov
        save_config(cfg)
        print(json.dumps({"ok": True, "overrides": len(ov)}))
        return 0
    print(
        "Usage: thor-config.py {dump|migrate|get KEY [DEFAULT]|set KEY VAL|apply-engine-preset NAME|env [APP_ID]|game-override APP_ID [--clear]}",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv[1:]))
