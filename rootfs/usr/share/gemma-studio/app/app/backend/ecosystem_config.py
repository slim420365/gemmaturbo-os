"""Gemma Studio v8.7.0 — Unified Ecosystem Config (~/.config/gemma-suite/cluster.json).

Single source of truth shared across Gemma Studio, Gemma Bench, and GemmaTurbo OS
companion workflows (pairing_token, saved_nodes, update_channel, default_model,
auto_route_enabled, and auto_push_thor_updates). Automatically migrates existing
settings from ~/.config/gemma-studio/compute_mesh.json on first read.
"""
from __future__ import annotations

import json
import os
import secrets
from pathlib import Path
from typing import Any

CLUSTER_DIR = Path.home() / ".config" / "gemma-suite"
CLUSTER_PATH = CLUSTER_DIR / "cluster.json"
LEGACY_MESH_PATH = Path.home() / ".config" / "gemma-studio" / "compute_mesh.json"

DEFAULT_CLUSTER: dict[str, Any] = {
    "protocol": "1.0",
    "pairing_token": "",
    "saved_nodes": [],
    "update_channel": "stable",
    "default_model": "",
    "auto_route_enabled": True,
    "auto_push_thor_updates": False,
}


def load_cluster() -> dict[str, Any]:
    CLUSTER_DIR.mkdir(parents=True, exist_ok=True)
    cfg = dict(DEFAULT_CLUSTER)
    loaded = False
    if CLUSTER_PATH.is_file():
        try:
            raw = json.loads(CLUSTER_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                cfg.update(raw)
                loaded = True
        except Exception:
            pass
    if not loaded and LEGACY_MESH_PATH.is_file():
        try:
            legacy = json.loads(LEGACY_MESH_PATH.read_text(encoding="utf-8"))
            if isinstance(legacy, dict):
                if legacy.get("pairing_token"):
                    cfg["pairing_token"] = str(legacy["pairing_token"])
                if isinstance(legacy.get("saved_nodes"), list):
                    cfg["saved_nodes"] = list(legacy["saved_nodes"])
        except Exception:
            pass
    if not cfg.get("pairing_token"):
        cfg["pairing_token"] = secrets.token_hex(16)
    if not loaded:
        save_cluster(cfg)
    return cfg


def save_cluster(cfg: dict[str, Any]) -> dict[str, Any]:
    CLUSTER_DIR.mkdir(parents=True, exist_ok=True)
    merged = dict(DEFAULT_CLUSTER)
    merged.update(cfg)
    CLUSTER_PATH.write_text(json.dumps(merged, indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(CLUSTER_PATH, 0o600)
    except OSError:
        pass
    return merged


def sync_from_mesh(mesh_cfg: dict[str, Any]) -> dict[str, Any]:
    cfg = load_cluster()
    if mesh_cfg.get("pairing_token"):
        cfg["pairing_token"] = str(mesh_cfg["pairing_token"])
    if isinstance(mesh_cfg.get("saved_nodes"), list):
        cfg["saved_nodes"] = list(mesh_cfg["saved_nodes"])
    return save_cluster(cfg)
