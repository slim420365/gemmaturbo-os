#!/usr/bin/env python3
"""GemmaTurbo OS v3.0.0 — Native Steam Library Tile Installer ("GemmaTurbo AI Mode").

Idempotently registers a non-Steam shortcut in Steam's binary shortcuts.vdf and installs
the bundled steam_art/gemmaturbo-os/ capsule, hero, logo, poster, and icon into
userdata/<uid>/config/grid/ with the exact Steam AppID hash. Pure Python stdlib.
"""
from __future__ import annotations

import argparse
import binascii
import json
import os
import shutil
import struct
import sys
from pathlib import Path
from typing import Any

BASE = Path(__file__).resolve().parent
NODE_DIR = BASE.parent
ART_DIR = NODE_DIR / "steam_art" / "gemmaturbo-os"

APP_NAME = "GemmaTurbo AI Mode"


def compute_shortcut_appid(exe: str, app_name: str) -> int:
    """Standard Steam non-Steam shortcut 32-bit AppID (CRC32 | 0x80000000)."""
    key = (exe + app_name).encode("utf-8")
    return (binascii.crc32(key) | 0x80000000) & 0xFFFFFFFF


def _read_cstr(buf: bytes, pos: int) -> tuple[str, int]:
    end = buf.index(b"\x00", pos)
    return buf[pos:end].decode("utf-8", errors="replace"), end + 1


def parse_binary_vdf(buf: bytes) -> dict[str, Any]:
    """Minimal recursive parser for Steam binary shortcuts.vdf."""
    pos = 0

    def parse_map() -> dict[str, Any]:
        nonlocal pos
        out: dict[str, Any] = {}
        while pos < len(buf):
            t = buf[pos]
            pos += 1
            if t == 0x08:  # end of map
                break
            key, pos = _read_cstr(buf, pos)
            if t == 0x00:
                out[key] = parse_map()
            elif t == 0x01:
                val, pos = _read_cstr(buf, pos)
                out[key] = val
            elif t == 0x02:
                val = struct.unpack_from("<I", buf, pos)[0]
                pos += 4
                out[key] = val
            else:
                raise ValueError(f"Unsupported VDF type byte: 0x{t:02x}")
        return out

    return parse_map()


def serialize_binary_vdf(data: dict[str, Any]) -> bytes:
    """Serialize dict back to Steam binary shortcuts.vdf format."""
    chunks: list[bytes] = []

    def emit_map(m: dict[str, Any]) -> None:
        for k, v in m.items():
            kb = str(k).encode("utf-8") + b"\x00"
            if isinstance(v, dict):
                chunks.append(b"\x00" + kb)
                emit_map(v)
                chunks.append(b"\x08")
            elif isinstance(v, int):
                chunks.append(b"\x02" + kb + struct.pack("<I", v & 0xFFFFFFFF))
            else:
                chunks.append(b"\x01" + kb + str(v).encode("utf-8") + b"\x00")

    emit_map(data)
    chunks.append(b"\x08")
    return b"".join(chunks)


def build_shortcut_entry(switcher_path: Path, icon_path: Path) -> dict[str, Any]:
    exe_str = f'"{switcher_path}"'
    appid = compute_shortcut_appid(exe_str, APP_NAME)
    return {
        "appid": appid,
        "AppName": APP_NAME,
        "Exe": exe_str,
        "StartDir": f'"{switcher_path.parent}"',
        "icon": str(icon_path) if icon_path.is_file() else "",
        "ShortcutPath": "",
        "LaunchOptions": "ai-kiosk",
        "IsHidden": 0,
        "AllowDesktopConfig": 1,
        "AllowOverlay": 0,
        "OpenVR": 0,
        "Devkit": 0,
        "DevkitGameID": "",
        "DevkitOverrideAppID": 0,
        "LastPlayTime": 0,
        "FlatpakAppID": "",
        "tags": {"0": "GemmaTurbo"},
    }


def find_steam_user_dirs(steam_root: Path | None = None) -> list[Path]:
    candidates = [steam_root] if steam_root else [
        Path.home() / ".steam" / "steam",
        Path.home() / ".local" / "share" / "Steam",
    ]
    seen: set[Path] = set()
    user_dirs: list[Path] = []
    for root in candidates:
        if not root or not root.exists():
            continue
        ud = root / "userdata"
        if not ud.is_dir():
            continue
        for child in sorted(ud.iterdir()):
            if child.is_dir() and child.name.isdigit():
                real = child.resolve()
                if real not in seen:
                    seen.add(real)
                    user_dirs.append(real)
    return user_dirs


def install_for_user_dir(user_dir: Path, switcher_path: Path, dry_run: bool = False) -> dict[str, Any]:
    cfg_dir = user_dir / "config"
    grid_dir = cfg_dir / "grid"
    vdf_path = cfg_dir / "shortcuts.vdf"
    entry = build_shortcut_entry(switcher_path, ART_DIR / "icon.png")
    appid = entry["appid"]

    root_vdf: dict[str, Any] = {"shortcuts": {}}
    if vdf_path.is_file():
        try:
            parsed = parse_binary_vdf(vdf_path.read_bytes())
            if isinstance(parsed.get("shortcuts"), dict):
                root_vdf = parsed
        except Exception:
            root_vdf = {"shortcuts": {}}

    shortcuts = root_vdf["shortcuts"]
    target_idx = None
    for idx, item in shortcuts.items():
        if isinstance(item, dict) and item.get("AppName") == APP_NAME:
            target_idx = idx
            break
    if target_idx is None:
        used = [int(k) for k in shortcuts.keys() if str(k).isdigit()]
        target_idx = str((max(used) + 1) if used else 0)
    shortcuts[target_idx] = entry

    art_installed: list[str] = []
    if not dry_run:
        cfg_dir.mkdir(parents=True, exist_ok=True)
        grid_dir.mkdir(parents=True, exist_ok=True)
        if vdf_path.is_file():
            shutil.copy2(vdf_path, vdf_path.with_suffix(".vdf.bak"))
        vdf_path.write_bytes(serialize_binary_vdf(root_vdf))
        art_map = {
            "poster.png": f"{appid}p.png",
            "capsule.png": f"{appid}.png",
            "hero.png": f"{appid}_hero.png",
            "logo.png": f"{appid}_logo.png",
            "icon.png": f"{appid}_icon.png",
        }
        for src_name, dst_name in art_map.items():
            src = ART_DIR / src_name
            if src.is_file():
                shutil.copy2(src, grid_dir / dst_name)
                art_installed.append(dst_name)

    return {
        "user_dir": str(user_dir),
        "appid": appid,
        "vdf_path": str(vdf_path),
        "art_installed": art_installed,
        "dry_run": dry_run,
    }


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Register GemmaTurbo AI Mode tile in Steam Big Picture")
    ap.add_argument("--steam-root", type=str, default="", help="Override Steam root directory")
    ap.add_argument("--dry-run", action="store_true", help="Compute AppID without writing files")
    args = ap.parse_args(argv)

    switcher = NODE_DIR / "gemma-node-mode-switch.sh"
    steam_root = Path(args.steam_root) if args.steam_root else None
    user_dirs = find_steam_user_dirs(steam_root)
    results = [install_for_user_dir(u, switcher, dry_run=args.dry_run) for u in user_dirs]
    print(json.dumps({"ok": True, "installed_count": len(results), "results": results}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
