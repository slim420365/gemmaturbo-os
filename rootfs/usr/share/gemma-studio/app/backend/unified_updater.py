"""Gemma Studio v8.7.0 — Unified Ecosystem Updater & Turbo OS Auto-Pusher.

Reads a single versioned release train manifest (`gemma-suite-release.json`)
covering Studio, Bench, GemmaTurbo OS, and Node Overlay. Checks connected
GemmaTurbo OS devices (:8795/api/launcher/status) and can push verified
`gemmaturbo-os-v*.zip` updates directly over LAN / USB-C with SHA-256 verification.
"""
from __future__ import annotations

import hashlib
import json
import re
import urllib.request
from pathlib import Path
from typing import Any

import httpx

from . import ecosystem_config

APP_DIR = Path(__file__).resolve().parents[1]
LOCAL_RELEASE_MANIFEST = Path(__file__).resolve().parents[2] / "gemma-suite-release.json"
REMOTE_RELEASE_MANIFEST = "https://raw.githubusercontent.com/slim420365/gemma-suite/main/gemma-suite-release.json"
THOR_CACHE_DIR = Path.home() / ".local" / "share" / "gemma-studio" / "updates"


def _ver_tuple(v: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", str(v or ""))
    return tuple(int(n) for n in nums[:4]) or (0,)


def _current_studio_ver() -> str:
    vf = APP_DIR / "VERSION"
    return vf.read_text(encoding="utf-8").strip() if vf.is_file() else "10.5.2"


def load_release_manifest(timeout: float = 4.0) -> dict[str, Any]:
    """Try GitHub raw release train manifest first, fall back to bundled copy."""
    try:
        req = urllib.request.Request(
            REMOTE_RELEASE_MANIFEST,
            headers={"User-Agent": "Gemma-Suite-Unified-Updater/10.5.2"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
            if isinstance(data, dict) and "components" in data:
                data["_source"] = "remote"
                return data
    except Exception:
        pass
    if LOCAL_RELEASE_MANIFEST.is_file():
        data = json.loads(LOCAL_RELEASE_MANIFEST.read_text(encoding="utf-8"))
        data["_source"] = "bundled"
        return data
    return {"protocol": "1.0", "min_protocol": "1.0", "components": {}, "_source": "empty"}


def check_all_updates() -> dict[str, Any]:
    manifest = load_release_manifest()
    comps = manifest.get("components") or {}
    studio_cur = _current_studio_ver()
    studio_lat = str((comps.get("studio") or {}).get("version") or studio_cur)
    bench_lat = str((comps.get("bench") or {}).get("version") or "")
    thor_lat = str((comps.get("gemmaturbo_os") or {}).get("version") or "")

    return {
        "ok": True,
        "manifest_source": manifest.get("_source", "unknown"),
        "min_protocol": manifest.get("min_protocol", "1.0"),
        "studio": {
            "current": studio_cur,
            "latest": studio_lat,
            "update_available": _ver_tuple(studio_lat) > _ver_tuple(studio_cur),
            "sha256": (comps.get("studio") or {}).get("sha256", ""),
            "download_url": (comps.get("studio") or {}).get("download_url", ""),
        },
        "bench": {
            "latest": bench_lat,
            "sha256": (comps.get("bench") or {}).get("sha256", ""),
            "download_url": (comps.get("bench") or {}).get("download_url", ""),
        },
        "gemmaturbo_os": {
            "latest": thor_lat,
            "sha256": (comps.get("gemmaturbo_os") or {}).get("sha256", ""),
            "download_url": (comps.get("gemmaturbo_os") or {}).get("download_url", ""),
        },
        "auto_push_thor_updates": bool(ecosystem_config.load_cluster().get("auto_push_thor_updates", False)),
    }


def _ensure_thor_zip(info: dict[str, Any]) -> tuple[Path | None, str, str]:
    """Return (zip_path, expected_sha256, error)."""
    THOR_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    ver = str(info.get("latest") or "").strip()
    expected = str(info.get("sha256") or "").strip().lower()
    url = str(info.get("download_url") or "").strip()
    if not ver or not url:
        return None, "", "Missing GemmaTurbo OS version or download URL in release manifest."

    dst = THOR_CACHE_DIR / f"gemmaturbo-os-v{ver}-thor.zip"
    if not dst.is_file():
        req = urllib.request.Request(url, headers={"User-Agent": "Gemma-Suite-Unified-Updater/10.5.2"})
        with urllib.request.urlopen(req, timeout=60.0) as r, dst.open("wb") as out:
            out.write(r.read())

    actual = hashlib.sha256(dst.read_bytes()).hexdigest().lower()
    if expected and actual != expected:
        dst.unlink(missing_ok=True)
        return None, "", f"SHA-256 mismatch for {dst.name}: expected {expected[:12]}, got {actual[:12]}"
    return dst, actual, ""


async def push_thor_update(host: str, port: int = 8795, pair_token: str = "") -> dict[str, Any]:
    """Check connected Turbo OS version and push verified update zip when newer."""
    updates = check_all_updates()
    thor_info = updates["gemmaturbo_os"]
    latest = str(thor_info.get("latest") or "")
    base_url = f"http://{host.strip()}:{int(port)}"
    token = pair_token.strip() or str(ecosystem_config.load_cluster().get("pairing_token") or "")
    headers = {"X-Pair-Token": token} if token else {}

    async with httpx.AsyncClient(timeout=20.0) as client:
        st_r = await client.get(f"{base_url}/api/launcher/status", headers=headers)
        if st_r.status_code != 200:
            return {"ok": False, "error": f"Turbo OS status returned HTTP {st_r.status_code}"}
        st = st_r.json()
        cur = str(st.get("version") or "0.0.0")
        if latest and _ver_tuple(latest) <= _ver_tuple(cur):
            return {"ok": True, "pushed": False, "current": cur, "latest": latest, "message": "Turbo OS is already up to date."}

        zip_path, sha, err = _ensure_thor_zip(thor_info)
        if not zip_path:
            return {"ok": False, "error": err}

        with zip_path.open("rb") as f:
            files = {"file": (zip_path.name, f, "application/zip")}
            data = {"sha256": sha, "pair_token": token}
            up_r = await client.post(f"{base_url}/api/launcher/push-update", files=files, data=data, headers=headers)
        if up_r.status_code >= 400:
            return {"ok": False, "error": f"push-update rejected ({up_r.status_code}): {up_r.text[:200]}"}
        return {"ok": True, "pushed": True, "from_version": cur, "to_version": latest, "sha256": sha, "response": up_r.json()}
