#!/usr/bin/env python3
"""Gemma Suite v10.10.0 — Cross-Platform Steam Game Mode Artwork & Metadata Installer.

Pure Python stdlib (zero external deps). Works on Bazzite, SteamOS, Fedora, Ubuntu, and Windows Steam.
- Auto-discovers native, symlinked, Flatpak, and Windows Steam roots (including Registry on Windows)
- Matches shortcuts flexibly across AppName, Exe, LaunchOptions, AND StartDir (fixes sh/python3 wrappers)
- Writes ALL 5 Steam Grid PNGs + <appid>_logo.json positioning metadata for BOTH stored and computed AppIDs
- Safely patches shortcuts.vdf (backing up to shortcuts.vdf.bak) with absolute 'icon' path & Steam 'tags'
- Installs 256x256 hicolor icons + AppStream .metainfo.xml + .desktop entries on Linux
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import struct
import sys
import zlib
from typing import Any

APP_DIR = pathlib.Path(__file__).resolve().parent
ART_ROOT = APP_DIR / "assets" / "steam_art"
META_ROOT = APP_DIR / "assets" / "metainfo"

EXE_KEYWORDS = {
    "gemma-studio-updater": ("gemma-update", "gemma_update", "gemma-1-update", "updater", "update-local", "update_local", "gemma_updater_app"),
    "gemma-studio": ("gemma-studio", "gemma_studio", "gemmastudio", "gemma_studio_app", "launch-gemma-studio"),
    "gemma-bench": ("gemma-bench", "gemma_bench", "gemmabench", "bench_server"),
    "gemmaturbo-os": ("gemmaturbo", "gemma-turbo", "gemma_turbo", "thor-switch", "gemma-node-mode-switch"),
}

DEFAULT_LOGO_JSON = {
    "logoPosition": {
        "pinnedPosition": "BottomLeft",
        "widthPct": 45,
        "heightPct": 45,
    }
}


def discover_steam_roots() -> list[pathlib.Path]:
    roots: list[pathlib.Path] = [
        pathlib.Path.home() / ".local" / "share" / "Steam",
        pathlib.Path.home() / ".steam" / "steam",
        pathlib.Path.home() / ".steam" / "root",
        pathlib.Path.home() / ".var" / "app" / "com.valvesoftware.Steam" / ".local" / "share" / "Steam",
        pathlib.Path.home() / ".var" / "app" / "com.valvesoftware.Steam" / ".steam" / "steam",
    ]
    if os.name == "nt":
        for drive in ("C:", "D:", "E:"):
            roots.append(pathlib.Path(f"{drive}\\Program Files (x86)\\Steam"))
            roots.append(pathlib.Path(f"{drive}\\Program Files\\Steam"))
            roots.append(pathlib.Path(f"{drive}\\Steam"))
        try:
            import winreg  # type: ignore
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
                sp, _ = winreg.QueryValueEx(k, "SteamPath")
                if sp:
                    roots.insert(0, pathlib.Path(sp))
        except Exception:
            pass
    return roots


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def _read_cstring(data: bytes, pos: int) -> tuple[str, int]:
    end = data.find(b"\x00", pos)
    if end == -1:
        return "", len(data)
    return data[pos:end].decode("utf-8", "ignore"), end + 1


def parse_binary_vdf(data: bytes) -> dict[str, Any]:
    pos = 0
    n = len(data)

    def parse_map() -> dict[str, Any]:
        nonlocal pos
        out: dict[str, Any] = {}
        while pos < n:
            t = data[pos]
            pos += 1
            if t == 0x08:
                break
            key, pos = _read_cstring(data, pos)
            if t == 0x00:
                out[key] = parse_map()
            elif t == 0x01:
                val, pos = _read_cstring(data, pos)
                out[key] = val
            elif t == 0x02:
                if pos + 4 <= n:
                    val = struct.unpack_from("<I", data, pos)[0]
                    pos += 4
                    out[key] = val
            elif t == 0x07:
                if pos + 8 <= n:
                    val = struct.unpack_from("<Q", data, pos)[0]
                    pos += 8
                    out[key] = val
            else:
                break
        return out

    return parse_map()


def serialize_binary_vdf(data: dict[str, Any]) -> bytes:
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


def compute_shortcut_appid(exe: str, appname: str) -> int:
    crc = zlib.crc32((exe + appname).encode("utf-8", "ignore")) & 0xFFFFFFFF
    return (crc | 0x80000000) & 0xFFFFFFFF


def _get_ci(entry: dict[str, Any], key_lower: str) -> tuple[str, Any]:
    for k, v in entry.items():
        if k.lower() == key_lower:
            return k, v
    return key_lower, None


def match_app(name: str, exe: str, launch_opts: str, start_dir: str, apps: list[dict]) -> dict | None:
    hay_name = _norm(name)
    hay_all = _norm(f"{exe} {launch_opts} {start_dir} {name}")
    ordered = sorted(apps, key=lambda a: (0 if "updater" in a["slug"] else 1, -len(a["slug"])))
    for app in ordered:
        slug = app["slug"]
        for alias in app.get("aliases", []):
            na = _norm(alias)
            if na and (na in hay_name or na in hay_all):
                return app
        for kw in EXE_KEYWORDS.get(slug, ()):
            if _norm(kw) in hay_all:
                return app
    return None


def install_desktop_icons_and_metadata(meta: dict) -> int:
    if os.name == "nt":
        return 0
    icon_dir = pathlib.Path.home() / ".local" / "share" / "icons" / "hicolor" / "256x256" / "apps"
    metainfo_dir = pathlib.Path.home() / ".local" / "share" / "metainfo"
    icon_dir.mkdir(parents=True, exist_ok=True)
    metainfo_dir.mkdir(parents=True, exist_ok=True)
    count = 0
    for app in meta.get("apps", []):
        slug = app["slug"]
        src_icon = ART_ROOT / slug / "icon.png"
        if src_icon.is_file():
            shutil.copy2(src_icon, icon_dir / f"{slug}.png")
            count += 1
        xml_src = META_ROOT / f"{app['app_id']}.metainfo.xml"
        if xml_src.is_file():
            shutil.copy2(xml_src, metainfo_dir / xml_src.name)
    return count


def apply_steam_grid(meta: dict, steam_roots: list[pathlib.Path] | None = None, diagnose: bool = False) -> dict:
    roots = steam_roots if steam_roots is not None else discover_steam_roots()
    apps = meta.get("apps", [])
    installed_files = 0
    patched_vdfs = 0
    matched_shortcuts: list[str] = []
    scanned_vdfs: list[str] = []
    seen_shortcuts: list[str] = []

    seen_userdata: set[pathlib.Path] = set()
    for sr in roots:
        ud = sr / "userdata"
        if not ud.is_dir():
            continue
        real_ud = ud.resolve()
        if real_ud in seen_userdata:
            continue
        seen_userdata.add(real_ud)

        for user_dir in sorted(ud.iterdir()):
            vdf_path = user_dir / "config" / "shortcuts.vdf"
            if not vdf_path.is_file():
                continue
            scanned_vdfs.append(str(vdf_path))
            raw_bytes = vdf_path.read_bytes()
            parsed = parse_binary_vdf(raw_bytes)
            sc_key, sc_map = _get_ci(parsed, "shortcuts")
            if not isinstance(sc_map, dict):
                continue

            grid_dir = user_dir / "config" / "grid"
            grid_dir.mkdir(parents=True, exist_ok=True)
            vdf_dirty = False

            for idx, entry in sc_map.items():
                if not isinstance(entry, dict):
                    continue
                _, name_v = _get_ci(entry, "appname")
                _, exe_v = _get_ci(entry, "exe")
                _, opts_v = _get_ci(entry, "launchoptions")
                _, sdir_v = _get_ci(entry, "startdir")
                _, appid_v = _get_ci(entry, "appid")

                name = str(name_v or "").strip()
                exe = str(exe_v or "")
                exe_unquoted = exe.strip().strip('"').strip("'")
                opts = str(opts_v or "")
                sdir = str(sdir_v or "")

                if diagnose:
                    seen_shortcuts.append(f"{name!r} (exe={exe!r}, opts={opts!r}, appid={appid_v})")

                match = match_app(name, exe_unquoted, opts, sdir, apps)
                if match is None:
                    continue

                candidate_ids: set[int] = set()
                if isinstance(appid_v, int) and appid_v != 0:
                    candidate_ids.add(appid_v & 0xFFFFFFFF)
                candidate_ids.add(compute_shortcut_appid(exe, name))
                candidate_ids.add(compute_shortcut_appid(exe_unquoted, name))

                slug = match["slug"]
                src_dir = ART_ROOT / slug
                if not src_dir.is_dir():
                    continue

                icon_dst_for_vdf = ""
                for appid in sorted(candidate_ids):
                    mapping = {
                        "poster.png": f"{appid}p.png",
                        "capsule.png": f"{appid}.png",
                        "hero.png": f"{appid}_hero.png",
                        "logo.png": f"{appid}_logo.png",
                        "icon.png": f"{appid}_icon.png",
                    }
                    for src_name, dst_name in mapping.items():
                        sp = src_dir / src_name
                        if sp.is_file():
                            dst_p = grid_dir / dst_name
                            shutil.copy2(sp, dst_p)
                            installed_files += 1
                            if src_name == "icon.png" and not icon_dst_for_vdf:
                                icon_dst_for_vdf = str(dst_p)
                    # Write <appid>_logo.json so Steam Game Mode positions the logo cleanly on the hero
                    logo_json_p = grid_dir / f"{appid}_logo.json"
                    logo_json_p.write_text(json.dumps(DEFAULT_LOGO_JSON, indent=2) + "\n", encoding="utf-8")
                    installed_files += 1

                # Patch missing/stale 'icon' and populate Steam 'tags' metadata in shortcuts.vdf
                icon_k, cur_icon = _get_ci(entry, "icon")
                if icon_dst_for_vdf and (not cur_icon or not pathlib.Path(str(cur_icon)).is_file()):
                    entry[icon_k] = icon_dst_for_vdf
                    vdf_dirty = True

                tags_k, cur_tags = _get_ci(entry, "tags")
                if not isinstance(cur_tags, dict) or len(cur_tags) == 0:
                    meta_tags = ["Gemma Suite"] + [str(t) for t in match.get("tags", [])[:3]]
                    entry[tags_k] = {str(i): t for i, t in enumerate(dict.fromkeys(meta_tags))}
                    vdf_dirty = True

                matched_shortcuts.append(f"{name} -> {slug} (ids={sorted(candidate_ids)})")

            if vdf_dirty:
                try:
                    shutil.copy2(vdf_path, vdf_path.with_suffix(".vdf.bak"))
                    vdf_path.write_bytes(serialize_binary_vdf(parsed))
                    patched_vdfs += 1
                except Exception:
                    pass

    return {
        "installed_files": installed_files,
        "patched_vdfs": patched_vdfs,
        "matched": matched_shortcuts,
        "scanned_vdfs": scanned_vdfs,
        "seen_shortcuts": seen_shortcuts,
    }


def write_desktop_entries(meta: dict) -> int:
    if os.name == "nt":
        return 0
    apps_dir = pathlib.Path.home() / ".local" / "share" / "applications"
    apps_dir.mkdir(parents=True, exist_ok=True)
    exec_map = {
        "gemma-studio": f"python3 {APP_DIR / 'gemma_studio_app.py'}",
        "gemma-studio-updater": f"python3 {APP_DIR / 'gemma_updater_app.py'}",
    }
    count = 0
    for app in meta.get("apps", []):
        slug = app["slug"]
        if slug not in exec_map:
            continue
        kw = ";".join(app.get("tags", [])) + ";"
        desktop_txt = (
            "[Desktop Entry]\n"
            "Type=Application\n"
            f"Name={app['title']}\n"
            f"GenericName={app.get('subtitle', app['title'])}\n"
            f"Comment={app.get('summary', '')}\n"
            f"Exec={exec_map[slug]}\n"
            f"Icon={slug}\n"
            f"Categories={app.get('category', 'Utility;')}\n"
            f"Keywords={kw}\n"
            f"StartupWMClass={slug}\n"
            "Terminal=false\n"
        )
        dst = apps_dir / f"{slug}.desktop"
        dst.write_text(desktop_txt, encoding="utf-8")
        try:
            dst.chmod(0o755)
        except Exception:
            pass
        count += 1
    return count


def main() -> int:
    meta_path = ART_ROOT / "steam-metadata.json"
    if not meta_path.is_file():
        print(f"Missing metadata: {meta_path}", file=sys.stderr)
        return 1
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if "--status" in sys.argv[1:]:
        print(json.dumps({"apps": [a["slug"] for a in meta.get("apps", [])], "version": meta.get("suite_version")}, indent=2))
        return 0
    diagnose = "--diagnose" in sys.argv[1:]
    icons = install_desktop_icons_and_metadata(meta)
    dentries = write_desktop_entries(meta)
    res = apply_steam_grid(meta, diagnose=diagnose)
    print(f"Installed {icons} hicolor icons + AppStream metadata + {dentries} .desktop entries.")
    print(f"Scanned {len(res['scanned_vdfs'])} Steam shortcuts.vdf file(s); patched {res['patched_vdfs']} with icon & tags metadata.")
    print(f"Steam Grid: {res['installed_files']} artwork/logo files applied across {len(res['matched'])} matched shortcuts.")
    for m in res["matched"]:
        print(f"  [MATCH] {m}")
    if diagnose:
        for s in res["seen_shortcuts"]:
            print(f"  [SEEN]  {s}")
    if res["matched"]:
        print("Restart Steam or switch Desktop -> Game Mode to reload the new artwork tiles & metadata.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
