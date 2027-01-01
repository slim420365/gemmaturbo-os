"""Gemma Suite v12.3.4 — Direct USB-C Wired Gemma Model Blob Transfer (10.88.0.2)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx

from gemma_core.models import is_allowed_gemma_model

OLLAMA_ROOTS = [
    Path.home() / ".ollama" / "models",
    Path("/usr/share/ollama/.ollama/models"),
]


def _find_ollama_models_root() -> Path | None:
    for r in OLLAMA_ROOTS:
        if (r / "manifests").is_dir() and (r / "blobs").is_dir():
            return r
    return None


def list_local_gemma_blobs() -> dict[str, Any]:
    root = _find_ollama_models_root()
    if not root:
        return {"ok": True, "models_root": "", "models": []}
    found: list[dict[str, Any]] = []
    lib_dir = root / "manifests" / "registry.ollama.ai" / "library"
    if lib_dir.is_dir():
        for model_dir in sorted(lib_dir.iterdir()):
            if not model_dir.is_dir() or not is_allowed_gemma_model(model_dir.name):
                continue
            for tag_file in sorted(model_dir.iterdir()):
                if not tag_file.is_file():
                    continue
                try:
                    mf = json.loads(tag_file.read_text(encoding="utf-8"))
                    layers = mf.get("layers") or []
                    total_bytes = sum(int(l.get("size") or 0) for l in layers)
                    found.append({
                        "model": f"{model_dir.name}:{tag_file.name}",
                        "layer_count": len(layers),
                        "total_mb": round(total_bytes / (1024 * 1024), 1),
                    })
                except Exception:
                    pass
    return {"ok": True, "models_root": str(root), "models": found}


async def transfer_gemma_blobs_to_peer(
    model: str,
    peer_ollama_url: str = "http://10.88.0.2:11434",
    dry_run: bool = False,
) -> dict[str, Any]:
    if not is_allowed_gemma_model(model):
        return {"ok": False, "error": "Only Gemma and Gemini models may be transferred."}
    peer = (peer_ollama_url or "http://10.88.0.2:11434").strip().rstrip("/")
    if not peer.startswith(("http://", "https://")):
        peer = "http://" + peer

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "model": model,
            "peer": peer,
            "transport": "usb-c-ncm" if "10.88.0." in peer else "lan",
            "status": "ready_to_stream_blobs",
        }

    root = _find_ollama_models_root()
    if not root:
        return {"ok": False, "error": "Local Ollama models directory not found."}
    name, tag = (model.split(":", 1) if ":" in model else (model, "latest"))
    mf_path = root / "manifests" / "registry.ollama.ai" / "library" / name / tag
    if not mf_path.is_file():
        return {"ok": False, "error": f"Local manifest not found for {model}."}

    mf = json.loads(mf_path.read_text(encoding="utf-8"))
    digests = [l.get("digest") for l in (mf.get("layers") or []) if l.get("digest")]
    uploaded = 0
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            for dig in digests:
                blob_file = root / "blobs" / dig.replace(":", "-")
                if not blob_file.is_file():
                    continue
                head = await client.head(f"{peer}/api/blobs/{dig}")
                if head.status_code == 200:
                    uploaded += 1
                    continue
                r = await client.post(f"{peer}/api/blobs/{dig}", content=blob_file.read_bytes())
                if r.status_code < 400:
                    uploaded += 1
        return {"ok": True, "model": model, "peer": peer, "layers_synced": uploaded, "total_layers": len(digests)}
    except Exception as exc:
        return {"ok": False, "model": model, "peer": peer, "error": str(exc)}
