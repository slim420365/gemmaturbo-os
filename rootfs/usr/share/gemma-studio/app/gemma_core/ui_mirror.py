"""Gemma Suite v12.3.4 — Single-Source Theme, Preset & Escalation Policy Mirror."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

MIRROR_PATH = Path.home() / ".config/gemma-suite/ui-mirror.json"
THOR_CFG_PATH = Path.home() / ".config/gemma-thor/config.json"

DEFAULT_MIRROR: dict[str, Any] = {
    "schema_version": "2.2",
    "theme": "obsidian",
    "ui_scale": "standard",
    "gemini_auto_escalate": 0,
    "quick_prompts": [
        "Summarize my active workspace",
        "Run hardware & thermal check",
        "Optimize this code for speed",
    ],
    "updated_at": 0,
}


def get_ui_mirror() -> dict[str, Any]:
    if MIRROR_PATH.is_file():
        try:
            data = json.loads(MIRROR_PATH.read_text(encoding="utf-8"))
            return {"ok": True, **{**DEFAULT_MIRROR, **data}}
        except Exception:
            pass
    return {"ok": True, **DEFAULT_MIRROR}


def update_ui_mirror(patch: dict[str, Any]) -> dict[str, Any]:
    cur = get_ui_mirror()
    cur.pop("ok", None)
    for k in ("theme", "ui_scale", "gemini_auto_escalate", "quick_prompts"):
        if k in patch and patch[k] is not None:
            cur[k] = patch[k]
    cur["updated_at"] = int(time.time())
    MIRROR_PATH.parent.mkdir(parents=True, exist_ok=True)
    MIRROR_PATH.write_text(json.dumps(cur, indent=2), encoding="utf-8")

    # Mirror active theme into GemmaTurbo OS config.json automatically if present
    synced_thor = False
    try:
        THOR_CFG_PATH.parent.mkdir(parents=True, exist_ok=True)
        tcfg = json.loads(THOR_CFG_PATH.read_text(encoding="utf-8")) if THOR_CFG_PATH.is_file() else {}
        tcfg["theme"] = cur["theme"]
        THOR_CFG_PATH.write_text(json.dumps(tcfg, indent=2), encoding="utf-8")
        synced_thor = True
    except Exception:
        pass

    return {"ok": True, "mirrored_to_thor": synced_thor, **cur}
