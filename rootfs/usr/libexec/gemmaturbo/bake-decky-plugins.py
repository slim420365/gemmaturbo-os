#!/usr/bin/env python3
"""
Pull and install CSS Loader & Animation Changer from the official Decky Store.
Used both during `bootc` image build (default: /usr/share/decky-plugins) and
live on-device by `gemmaturbo-user-sync` / `Install-GemmaTurbo-OS.sh` (--dest ~/homebrew/plugins).
"""
import argparse
import io
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

TARGETS = ("CSS Loader", "Animation Changer")
USER_AGENT = "GemmaTurbo-OS/5.8.0"


def install_plugins(dest_root: Path, only_missing: bool = False) -> int:
    dest_root.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(
        "https://plugins.deckbrew.xyz/plugins",
        headers={"User-Agent": USER_AGENT},
    )
    plugins = json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8"))

    installed = 0
    for target_name in TARGETS:
        match = next((p for p in plugins if p.get("name") == target_name), None)
        if not match or not match.get("versions"):
            print(f"[DECKY WARN] Plugin not found in Decky Store: {target_name}", file=sys.stderr)
            continue
        ver_info = match["versions"][0]
        h = ver_info["hash"]
        ver = ver_info.get("name", "latest")
        url = f"https://cdn.tzatzikiweeb.moe/file/steam-deck-homebrew/versions/{h}.zip"
        zreq = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        data = urllib.request.urlopen(zreq, timeout=60).read()
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            top_dirs = {n.split("/", 1)[0] for n in zf.namelist() if "/" in n}
            if only_missing and top_dirs and all((dest_root / d).exists() for d in top_dirs):
                print(f"[DECKY] {target_name} already installed in {dest_root} — skipping.")
                continue
            print(f"[DECKY] Installing {target_name} ({ver}) into {dest_root}")
            zf.extractall(dest_root)
            installed += 1
    return installed


def main() -> int:
    ap = argparse.ArgumentParser(description="Install Decky CSS Loader & Animation Changer")
    ap.add_argument("--dest", default="/usr/share/decky-plugins", help="Destination plugins directory")
    ap.add_argument("--only-missing", action="store_true", help="Skip plugins already present in dest")
    args = ap.parse_args()
    install_plugins(Path(args.dest), only_missing=args.only_missing)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
