#!/usr/bin/env python3
"""Bake CSS Loader & Animation Changer into /usr/share/decky-plugins during bootc build."""
import io
import json
import urllib.request
import zipfile
from pathlib import Path

dest_root = Path("/usr/share/decky-plugins")
dest_root.mkdir(parents=True, exist_ok=True)
req = urllib.request.Request(
    "https://plugins.deckbrew.xyz/plugins",
    headers={"User-Agent": "GemmaTurbo-OS-Builder/5.1.0"},
)
plugins = json.loads(urllib.request.urlopen(req, timeout=30).read().decode())

for target_name in ("CSS Loader", "Animation Changer"):
    match = next((p for p in plugins if p.get("name") == target_name), None)
    if not match or not match.get("versions"):
        raise RuntimeError(f"Decky Store plugin not found: {target_name}")
    h = match["versions"][0]["hash"]
    ver = match["versions"][0].get("name", "latest")
    url = f"https://cdn.tzatzikiweeb.moe/file/steam-deck-homebrew/versions/{h}.zip"
    print(f"[DECKY] Baking {target_name} ({ver}) from {url}")
    zreq = urllib.request.Request(url, headers={"User-Agent": "GemmaTurbo-OS-Builder/5.1.0"})
    data = urllib.request.urlopen(zreq, timeout=60).read()
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        zf.extractall(dest_root)
