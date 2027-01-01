"""Gemma Suite v12.3.4 — A/B Atomic Self-Healing Update & Rollback Engine."""
from __future__ import annotations

import shutil
import time
from pathlib import Path
from typing import Any

STUDIO_SLOT = Path.home() / ".local/share/gemma-studio"
STUDIO_PREV = Path.home() / ".local/share/gemma-studio.prev"
NODE_SLOT = Path.home() / ".local/share/gemma-node"
NODE_PREV = Path.home() / ".local/share/gemma-node.prev"
ROLLBACK_LOG = Path("/tmp/gemmaturbo-rollback.log")


def get_ab_status() -> dict[str, Any]:
    return {
        "ok": True,
        "studio_active": STUDIO_SLOT.is_dir(),
        "studio_prev_ready": STUDIO_PREV.is_dir(),
        "node_active": NODE_SLOT.is_dir(),
        "node_prev_ready": NODE_PREV.is_dir(),
        "last_rollback_log": ROLLBACK_LOG.read_text(encoding="utf-8").strip() if ROLLBACK_LOG.is_file() else "",
    }


def snapshot_current_slots() -> dict[str, Any]:
    snapshotted: list[str] = []
    for active, prev, label in ((STUDIO_SLOT, STUDIO_PREV, "studio"), (NODE_SLOT, NODE_PREV, "node")):
        if active.is_dir():
            if prev.exists():
                shutil.rmtree(prev, ignore_errors=True)
            shutil.copytree(active, prev, symlinks=True, ignore=shutil.ignore_patterns(".venv", "__pycache__", "*.pyc"))
            snapshotted.append(label)
    return {"ok": True, "snapshotted": snapshotted, "timestamp": int(time.time())}


def rollback_to_prev(target: str = "all") -> dict[str, Any]:
    rolled: list[str] = []
    pairs = []
    if target in ("all", "studio"):
        pairs.append((STUDIO_SLOT, STUDIO_PREV, "studio"))
    if target in ("all", "node"):
        pairs.append((NODE_SLOT, NODE_PREV, "node"))

    for active, prev, label in pairs:
        if prev.is_dir():
            failed = active.parent / f"{active.name}.failed"
            if failed.exists():
                shutil.rmtree(failed, ignore_errors=True)
            if active.exists():
                active.rename(failed)
            prev.rename(active)
            # Preserve existing .venv if present on failed slot
            if (failed / ".venv").is_dir() and not (active / ".venv").exists():
                (failed / ".venv").rename(active / ".venv")
            shutil.rmtree(failed, ignore_errors=True)
            rolled.append(label)

    if rolled:
        ROLLBACK_LOG.write_text(f"Rolled back {', '.join(rolled)} at {int(time.time())}\n", encoding="utf-8")
    return {"ok": bool(rolled), "rolled_back": rolled, "message": "Rollback complete." if rolled else "No .prev snapshot available."}
