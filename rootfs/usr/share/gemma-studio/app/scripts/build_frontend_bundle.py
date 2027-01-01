#!/usr/bin/env python3
"""Gemma Suite v12.3.4 — Reproducible Zero-Dependency Frontend Bundle Consolidator."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

FE_DIR = Path(__file__).resolve().parent.parent / "app" / "frontend"


def build_bundles(css_files: list[str], js_files: list[str], version: str = "12.3.4") -> dict:
    css_parts: list[str] = [f"/* Gemma Studio v{version} Consolidated CSS Bundle ({len(css_files)} files) */"]
    raw_css_bytes = 0
    for name in css_files:
        p = FE_DIR / name
        if not p.is_file():
            raise FileNotFoundError(f"Missing CSS file: {name}")
        txt = p.read_text(encoding="utf-8")
        raw_css_bytes += len(txt.encode("utf-8"))
        # Safe lightweight compaction: collapse runs of blank lines without altering selectors/strings
        compact = re.sub(r"\n{3,}", "\n\n", txt.strip())
        css_parts.append(f"\n/* === {name} === */\n{compact}\n")
    css_out = "\n".join(css_parts)
    css_bundle = FE_DIR / "gemma-studio.bundle.css"
    css_bundle.write_text(css_out, encoding="utf-8")

    js_parts: list[str] = [f"/* Gemma Studio v{version} Consolidated JS Bundle ({len(js_files)} files) */"]
    raw_js_bytes = 0
    for name in js_files:
        p = FE_DIR / name
        if not p.is_file():
            raise FileNotFoundError(f"Missing JS file: {name}")
        txt = p.read_text(encoding="utf-8")
        raw_js_bytes += len(txt.encode("utf-8"))
        js_parts.append(f"\n;// === {name} ===\n{txt.strip()}\n;")
    js_out = "\n".join(js_parts)
    js_bundle = FE_DIR / "gemma-studio.bundle.js"
    js_bundle.write_text(js_out, encoding="utf-8")

    manifest = {
        "version": version,
        "requests_before": len(css_files) + len(js_files),
        "requests_after": 2,
        "css": {
            "bundle": css_bundle.name,
            "sources": css_files,
            "raw_bytes": raw_css_bytes,
            "bundle_bytes": css_bundle.stat().st_size,
            "sha256": hashlib.sha256(css_bundle.read_bytes()).hexdigest(),
        },
        "js": {
            "bundle": js_bundle.name,
            "sources": js_files,
            "raw_bytes": raw_js_bytes,
            "bundle_bytes": js_bundle.stat().st_size,
            "sha256": hashlib.sha256(js_bundle.read_bytes()).hexdigest(),
        },
    }
    (FE_DIR / "bundle-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest
