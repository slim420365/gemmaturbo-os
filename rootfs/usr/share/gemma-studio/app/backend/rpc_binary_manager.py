"""Gemma Studio v10.5.2 — Universal Cross-OS llama.cpp rpc-server & llama-server Manager.

Works across Linux (Fedora, Ubuntu, Debian, Arch, openSUSE, generic x86_64/ARM64),
macOS (Apple Silicon & Intel), and Windows (x64 & ARM64).

Hotfix v8.8.2:
- Reads `/etc/os-release` (ID / ID_LIKE) + architecture to build a universal ranked
  score across ALL release assets returned by `ggml-org/llama.cpp` (never hardcoded
  to Ubuntu only). Prefers exact distro match, then portable generic Linux/Windows/macOS
  CPU build, then Vulkan fallback.
- Checks both `rpc-server` and `ggml-rpc-server` binary aliases.
- Copies all companion shared libraries (.so*, .dylib*, .dll) alongside executables.
- Includes `detected_os`, `detected_distro`, `candidate_assets`, and `selected_asset`
  in every response so troubleshooting is crystal clear on any OS.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import stat
import tarfile
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

from datetime import datetime, timezone

USER_BIN_DIR = Path.home() / ".local" / "share" / "gemma-studio" / "bin"
METADATA_FILE = USER_BIN_DIR / "installed_release.json"
BUNDLED_BIN_ROOT = Path(__file__).resolve().parents[1] / "bin"
LLAMA_RELEASES_API = "https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=5"


def detect_os_profile() -> dict[str, Any]:
    """Detect OS family, Linux distro ID/ID_LIKE, and normalized CPU architecture."""
    sys_name = platform.system().lower()
    mach = platform.machine().lower()
    if any(k in mach for k in ("arm64", "aarch64")):
        arch = "arm64"
    elif any(k in mach for k in ("x86_64", "amd64", "x64")):
        arch = "x64"
    else:
        arch = mach

    if sys_name.startswith("win"):
        return {"os": "windows", "arch": arch, "distro": "windows", "id_like": [], "platform_key": f"win-{arch}"}
    if sys_name == "darwin":
        return {"os": "macos", "arch": arch, "distro": "macos", "id_like": ["darwin"], "platform_key": f"macos-{arch}"}

    distro = "linux"
    id_like: list[str] = []
    os_release = Path("/etc/os-release")
    if os_release.is_file():
        try:
            for line in os_release.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("ID="):
                    distro = line.split("=", 1)[1].strip().strip('"').lower()
                elif line.startswith("ID_LIKE="):
                    raw_like = line.split("=", 1)[1].strip().strip('"').lower()
                    id_like = [tok for tok in raw_like.split() if tok]
        except Exception:
            pass
    return {"os": "linux", "arch": arch, "distro": distro, "id_like": id_like, "platform_key": f"linux-{arch}"}


def detect_platform_key() -> str:
    return str(detect_os_profile()["platform_key"])


def _binary_aliases() -> tuple[list[str], list[str]]:
    ext = ".exe" if platform.system().lower().startswith("win") else ""
    return [f"rpc-server{ext}", f"ggml-rpc-server{ext}"], [f"llama-server{ext}"]


def find_binary(name: str) -> dict[str, Any]:
    pkey = detect_platform_key()
    ext = ".exe" if platform.system().lower().startswith("win") else ""
    names = [name]
    if name.startswith("rpc-server"):
        names.append(f"ggml-rpc-server{ext}")
    elif name.startswith("ggml-rpc-server"):
        names.append(f"rpc-server{ext}")

    for n in names:
        for p in (BUNDLED_BIN_ROOT / pkey / n, USER_BIN_DIR / n):
            if p.is_file():
                return {
                    "found": True,
                    "path": str(p),
                    "source": "bundled" if BUNDLED_BIN_ROOT in p.parents else "managed",
                }
        hit = shutil.which(n)
        if hit:
            return {"found": True, "path": hit, "source": "system_path"}
    return {"found": False, "path": "", "source": "missing"}


def get_installed_metadata() -> dict[str, Any]:
    if METADATA_FILE.is_file():
        try:
            data = json.loads(METADATA_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def _save_installed_metadata(meta: dict[str, Any]) -> None:
    try:
        USER_BIN_DIR.mkdir(parents=True, exist_ok=True)
        METADATA_FILE.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    except Exception:
        pass


def get_binary_status() -> dict[str, Any]:
    prof = detect_os_profile()
    ext = ".exe" if prof["os"] == "windows" else ""
    rpc_info = find_binary(f"rpc-server{ext}")
    llama_info = find_binary(f"llama-server{ext}")
    installed = bool(rpc_info.get("found") and llama_info.get("found"))
    meta = get_installed_metadata()
    return {
        "ok": True,
        "platform": prof["platform_key"],
        "detected_os": prof,
        "bundled_dir": str(BUNDLED_BIN_ROOT / prof["platform_key"]),
        "managed_dir": str(USER_BIN_DIR),
        "installed": installed,
        "installed_tag": str(meta.get("tag") or "") if installed else "",
        "installed_asset": str(meta.get("asset") or "") if installed else "",
        "installed_at": str(meta.get("installed_at") or "") if installed else "",
        "rpc_server": rpc_info,
        "llama_server": llama_info,
    }


def check_for_updates(timeout: float = 20.0) -> dict[str, Any]:
    """Check latest compatible ggml-org/llama.cpp release without downloading the archive."""
    prof = detect_os_profile()
    status = get_binary_status()
    installed_tag = str(status.get("installed_tag") or "")
    try:
        req = urllib.request.Request(
            LLAMA_RELEASES_API,
            headers={"User-Agent": "Gemma-Studio-RPC-Manager/10.5.2", "Accept": "application/vnd.github+json"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            releases = json.loads(resp.read().decode("utf-8"))
        if not isinstance(releases, list):
            releases = [releases]
        for rel in releases:
            assets = rel.get("assets") or []
            picked, cands = _choose_best_asset(assets, prof)
            if picked is not None:
                latest_tag = str(rel.get("tag_name") or "")
                aname = str(picked.get("name") or "")
                rel_url = str(rel.get("html_url") or "https://github.com/ggml-org/llama.cpp/releases")
                if not status["installed"]:
                    update_available = True
                elif installed_tag:
                    update_available = latest_tag != installed_tag
                else:
                    update_available = True
                return {
                    "ok": True,
                    "detected_os": prof,
                    "installed": status["installed"],
                    "installed_tag": installed_tag,
                    "latest_tag": latest_tag,
                    "update_available": update_available,
                    "selected_asset": aname,
                    "candidate_assets": cands,
                    "release_url": rel_url,
                    "status": status,
                }
        return {
            "ok": False,
            "detected_os": prof,
            "installed": status["installed"],
            "installed_tag": installed_tag,
            "error": f"No compatible llama.cpp prebuilt archive found for {prof['distro']} ({prof['os']}-{prof['arch']}).",
            "status": status,
        }
    except urllib.error.HTTPError as exc:
        return {"ok": False, "detected_os": prof, "error": f"GitHub HTTP {exc.code}: {exc.reason}", "status": status}
    except Exception as exc:
        return {"ok": False, "detected_os": prof, "error": str(exc), "status": status}


def _arch_matches(name_lower: str, arch: str) -> bool:
    if arch == "x64":
        return any(t in name_lower for t in ("x64", "x86_64", "amd64")) and "arm64" not in name_lower and "aarch64" not in name_lower
    if arch == "arm64":
        return any(t in name_lower for t in ("arm64", "aarch64"))
    return arch in name_lower


def _rank_asset(asset_name: str, prof: dict[str, Any]) -> int:
    """Universally score every release asset for any OS / Linux distro / arch. Lower is better; -1 = incompatible."""
    n = asset_name.lower()
    if not (n.endswith(".zip") or n.endswith(".tar.gz") or n.endswith(".tgz")):
        return -1
    if any(bad in n for bad in ("cudart", "source", "sha256", "xcframework", "debug", "symbols")):
        return -1
    if not _arch_matches(n, prof["arch"]):
        return -1

    is_heavy_gpu = any(g in n for g in ("cuda", "rocm", "hip", "sycl", "openvino", "kompute", "musa", "cann"))
    is_vulkan = "vulkan" in n
    is_cpu_only = not is_heavy_gpu and not is_vulkan

    os_kind = prof["os"]
    if os_kind == "windows":
        if not any(t in n for t in ("bin-win", "windows", "-win-")):
            return -1
        if "cpu" in n or is_cpu_only:
            return 0
        if "avx" in n:
            return 1
        if is_vulkan:
            return 2
        return -1

    if os_kind == "macos":
        if not any(t in n for t in ("macos", "darwin", "osx")):
            return -1
        return 0 if is_cpu_only else 1

    # Linux (works for Fedora, Ubuntu, Debian, Arch, openSUSE, RHEL, Alpine, etc.)
    if not any(t in n for t in ("linux", "ubuntu", "debian", "fedora", "rhel", "centos", "suse", "openeuler", "arch", "alpine")):
        return -1

    distro = prof.get("distro", "")
    id_like = prof.get("id_like", [])
    if is_heavy_gpu:
        return -1  # Avoid giant driver-locked archives by default

    # Priority 0: Exact distro match (e.g. fedora on Fedora, ubuntu on Ubuntu)
    if distro and distro != "linux" and distro in n:
        return 0 if is_cpu_only else 1
    # Priority 2: ID_LIKE match (e.g. debian for Linux Mint/Pop!_OS)
    if any(like in n for like in id_like):
        return 2 if is_cpu_only else 3
    # Priority 4: Generic portable Linux / Ubuntu CI build (works on Fedora, Arch, etc. for x86_64/arm64)
    if "ubuntu" in n or "linux" in n:
        return 4 if is_cpu_only else 5
    # Priority 6: Any other compatible Linux distro build as last resort
    return 6 if is_cpu_only else 7


def _choose_best_asset(assets: list[dict[str, Any]], prof: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
    scored: list[tuple[int, int, dict[str, Any]]] = []
    for a in assets:
        name = str(a.get("name") or "")
        score = _rank_asset(name, prof)
        if score >= 0:
            scored.append((score, int(a.get("size") or 0), a))
    scored.sort(key=lambda item: (item[0], item[1]))
    candidates = [str(item[2].get("name") or "") for item in scored[:8]]
    return (scored[0][2] if scored else None), candidates


def _extract_archive(archive: Path, extract_dir: Path) -> None:
    if archive.name.endswith(".zip"):
        with zipfile.ZipFile(archive, "r") as z:
            z.extractall(extract_dir)
    else:
        with tarfile.open(archive, "r:gz") as t:
            try:
                t.extractall(extract_dir, filter="data")
            except TypeError:
                t.extractall(extract_dir)


def _is_shared_lib(name: str) -> bool:
    n = name.lower()
    return ".so" in n or n.endswith(".dylib") or n.endswith(".dll")


def install_latest_binaries(timeout: float = 180.0) -> dict[str, Any]:
    """Query recent ggml-org/llama.cpp releases, pick best match for this OS/distro/arch, and install."""
    prof = detect_os_profile()
    is_win = prof["os"] == "windows"
    ext = ".exe" if is_win else ""
    rpc_aliases, srv_aliases = _binary_aliases()
    USER_BIN_DIR.mkdir(parents=True, exist_ok=True)

    try:
        req = urllib.request.Request(
            LLAMA_RELEASES_API,
            headers={"User-Agent": "Gemma-Studio-RPC-Manager/10.5.2", "Accept": "application/vnd.github+json"},
        )
        with urllib.request.urlopen(req, timeout=20.0) as resp:
            releases = json.loads(resp.read().decode("utf-8"))
        if not isinstance(releases, list):
            releases = [releases]

        chosen = None
        candidates: list[str] = []
        tag = ""
        rel_url = "https://github.com/ggml-org/llama.cpp/releases"

        for rel in releases:
            assets = rel.get("assets") or []
            picked, cands = _choose_best_asset(assets, prof)
            if picked is not None:
                chosen = picked
                candidates = cands
                tag = str(rel.get("tag_name") or "")
                rel_url = str(rel.get("html_url") or rel_url)
                break

        if chosen is None:
            return {
                "ok": False,
                "detected_os": prof,
                "error": f"No compatible llama.cpp prebuilt archive found for {prof['distro']} ({prof['os']}-{prof['arch']}).",
                "release_url": rel_url,
                "status": get_binary_status(),
            }

        dl_url = str(chosen["browser_download_url"])
        aname = str(chosen["name"])
        installed: list[str] = []
        libs_copied = 0

        with tempfile.TemporaryDirectory(prefix="gemma_rpc_") as td:
            archive = Path(td) / aname
            dl_req = urllib.request.Request(dl_url, headers={"User-Agent": "Gemma-Studio-RPC-Manager/10.5.2"})
            with urllib.request.urlopen(dl_req, timeout=timeout) as r, archive.open("wb") as out:
                shutil.copyfileobj(r, out)
            if not archive.is_file() or archive.stat().st_size == 0:
                return {
                    "ok": False,
                    "detected_os": prof,
                    "selected_asset": aname,
                    "candidate_assets": candidates,
                    "tag": tag,
                    "error": f"Downloaded archive {aname} was empty.",
                    "release_url": rel_url,
                    "status": get_binary_status(),
                }

            extract_dir = Path(td) / "ext"
            extract_dir.mkdir()
            _extract_archive(archive, extract_dir)

            for f in extract_dir.rglob("*"):
                if f.is_file() and _is_shared_lib(f.name):
                    try:
                        shutil.copy2(f, USER_BIN_DIR / f.name)
                        libs_copied += 1
                    except Exception:
                        pass

            for canonical, aliases in ((f"rpc-server{ext}", rpc_aliases), (f"llama-server{ext}", srv_aliases)):
                hit: Path | None = None
                for alias in aliases:
                    hits = [h for h in extract_dir.rglob(alias) if h.is_file()]
                    if hits:
                        hit = hits[0]
                        break
                if hit is not None:
                    dst = USER_BIN_DIR / canonical
                    shutil.copy2(hit, dst)
                    if not is_win:
                        st = os.stat(dst)
                        os.chmod(dst, st.st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
                    installed.append(str(dst))

        if not installed:
            return {
                "ok": False,
                "detected_os": prof,
                "selected_asset": aname,
                "candidate_assets": candidates,
                "tag": tag,
                "error": f"Extracted {aname} ({tag}), but neither rpc-server nor llama-server was found inside.",
                "release_url": rel_url,
                "status": get_binary_status(),
            }

        _save_installed_metadata({
            "tag": tag,
            "asset": aname,
            "platform": prof["platform_key"],
            "detected_os": prof,
            "libs_copied": libs_copied,
            "installed_at": datetime.now(timezone.utc).isoformat(),
        })
        return {
            "ok": True,
            "detected_os": prof,
            "tag": tag,
            "asset": aname,
            "selected_asset": aname,
            "candidate_assets": candidates,
            "installed": installed,
            "libs_copied": libs_copied,
            "status": get_binary_status(),
        }
    except urllib.error.HTTPError as exc:
        return {
            "ok": False,
            "detected_os": prof,
            "error": f"GitHub HTTP {exc.code}: {exc.reason}",
            "status": get_binary_status(),
        }
    except Exception as exc:
        return {"ok": False, "detected_os": prof, "error": str(exc), "status": get_binary_status()}
