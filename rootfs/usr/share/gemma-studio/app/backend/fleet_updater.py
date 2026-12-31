"""Gemma Suite v12.3.4 — One-Click Fleet Push-Updates & Ventoy USB Sync Engine."""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import httpx

from . import compute_mesh
from gemma_core.contracts import SUITE_VERSIONS


def _find_ventoy_mounts() -> list[dict[str, str]]:
    mounts: list[dict[str, str]] = []
    search_roots = [Path("/run/media"), Path("/media"), Path("/mnt"), Path("/Volumes")]
    for root in search_roots:
        if not root.is_dir():
            continue
        for child in root.iterdir():
            candidates = [child]
            if child.is_dir() and root == Path("/run/media"):
                candidates.extend([c for c in child.iterdir() if c.is_dir()])
            for c in candidates:
                name_l = c.name.lower()
                if "ventoy" in name_l or (c / "Gemma_Models").is_dir() or (c / "Gemma_Bench").is_dir():
                    mounts.append({"name": c.name, "path": str(c), "type": "ventoy_usb"})
    return mounts


def list_fleet_update_targets() -> dict[str, Any]:
    cfg = compute_mesh.get_mesh_config()
    nodes = cfg.get("saved_nodes", []) if isinstance(cfg, dict) else []
    usb_targets = _find_ventoy_mounts()
    return {
        "ok": True,
        "suite_version": SUITE_VERSIONS["gemma_suite"],
        "os_version": SUITE_VERSIONS["gemmaturbo_os"],
        "bench_version": SUITE_VERSIONS["gemma_bench"],
        "mesh_nodes": nodes,
        "ventoy_usb_targets": usb_targets,
        "total_targets": len(nodes) + len(usb_targets),
    }


async def push_fleet_update(sync_ventoy: bool = True, notify_nodes: bool = True) -> dict[str, Any]:
    targets = list_fleet_update_targets()
    node_results: list[dict[str, Any]] = []
    usb_results: list[dict[str, Any]] = []

    if notify_nodes:
        async with httpx.AsyncClient(timeout=5.0) as client:
            for n in targets["mesh_nodes"]:
                url = str(n.get("url") or n.get("host") or "").rstrip("/")
                if not url:
                    continue
                if not url.startswith(("http://", "https://")):
                    url = f"http://{url}:8790"
                try:
                    r = await client.post(f"{url}/api/update", json={"version": SUITE_VERSIONS["gemma_suite"]})
                    node_results.append({"node": n.get("name", url), "ok": r.status_code < 400, "status": r.status_code})
                except Exception as exc:
                    node_results.append({"node": n.get("name", url), "ok": False, "error": str(exc)})

    if sync_ventoy:
        manifest_src = Path(__file__).resolve().parent.parent / "update-manifest.json"
        for usb in targets["ventoy_usb_targets"]:
            dst_dir = Path(usb["path"]) / "Gemma_Suite_Updates"
            try:
                dst_dir.mkdir(parents=True, exist_ok=True)
                if manifest_src.is_file():
                    shutil.copy2(manifest_src, dst_dir / "update-manifest.json")
                usb_results.append({"usb": usb["name"], "ok": True, "path": str(dst_dir)})
            except Exception as exc:
                usb_results.append({"usb": usb["name"], "ok": False, "error": str(exc)})

    return {
        "ok": True,
        "suite_version": SUITE_VERSIONS["gemma_suite"],
        "nodes_updated": node_results,
        "usb_synced": usb_results,
    }
