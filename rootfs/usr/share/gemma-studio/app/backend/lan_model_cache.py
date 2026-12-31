"""Gemma Studio v8.7.0 — Shared LAN GGUF Model Cache.

Lets newly paired PCs, handhelds, and GemmaTurbo OS nodes pull GGUF models from
the primary host over LAN / USB-C instead of re-downloading from the internet.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

MODEL_DIRS = [
    Path.home() / ".local" / "share" / "gemma-studio" / "models",
    Path.home() / "models",
    Path.home() / ".cache" / "gemma-studio" / "models",
]
_SHA_CACHE: dict[tuple[str, int, int], str] = {}


def _file_sha256(path: Path) -> str:
    st = path.stat()
    key = (str(path), st.st_size, int(st.st_mtime))
    if key in _SHA_CACHE:
        return _SHA_CACHE[key]
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    digest = h.hexdigest()
    _SHA_CACHE[key] = digest
    return digest


def list_shared_models() -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for d in MODEL_DIRS:
        if not d.is_dir():
            continue
        for p in sorted(d.glob("*.gguf")):
            if not p.is_file() or p.name in seen:
                continue
            seen.add(p.name)
            st = p.stat()
            items.append({
                "name": p.name,
                "size_bytes": st.st_size,
                "size_mb": round(st.st_size / (1024 * 1024), 1),
                "sha256": _file_sha256(p),
                "download_path": f"/api/ecosystem/models/{p.name}",
            })
    return {
        "ok": True,
        "count": len(items),
        "dirs": [str(d) for d in MODEL_DIRS],
        "models": items,
    }


def resolve_model_path(filename: str) -> Path | None:
    """Safely resolve a requested .gguf filename without path traversal."""
    if not filename or "/" in filename or "\\" in filename or not filename.endswith(".gguf"):
        return None
    for d in MODEL_DIRS:
        if not d.is_dir():
            continue
        root = d.resolve()
        candidate = (root / filename).resolve()
        if candidate.parent == root and candidate.is_file():
            return candidate
    return None
