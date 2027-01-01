"""Gemma Studio v10.5.2 — Power-User Cluster Ops:
- #1 Persistent Cluster Inventory & Auto-Reconnect
- #3 Live Cluster Benchmark & Weakest-Link Tuner
- #4 Named Cluster Profiles (Solo Laptop, Desk Stack, Full Closet Stack)
- #6 Exportable Redacted Diagnostics Bundle
- #7 Zero-Config Backup & Restore
"""
from __future__ import annotations

import json
import os
import pathlib
import platform
import re
import time
import urllib.request
from typing import Any

from . import beginner_setup as _bs
from . import closet_ops as _co
from . import network_links as _nl

_CFG_DIR = pathlib.Path.home() / ".config" / "gemma-studio"
_INVENTORY_FILE = _CFG_DIR / "cluster_inventory.json"
_PROFILES_FILE = _CFG_DIR / "cluster_profiles.json"


def _write_private_json(path: pathlib.Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except Exception:
        pass


def _read_json(path: pathlib.Path, default: Any) -> Any:
    try:
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return default


# --- #1 Persistent Cluster Inventory & Auto-Reconnect ---
def list_inventory() -> dict[str, Any]:
    items = _read_json(_INVENTORY_FILE, [])
    if not isinstance(items, list):
        items = []
    safe = []
    for it in items:
        row = dict(it)
        if row.get("token"):
            row["has_token"] = True
            row["token"] = "***"
        else:
            row["has_token"] = False
        safe.append(row)
    return {"ok": True, "count": len(safe), "nodes": safe}


def save_inventory_node(node: dict[str, Any]) -> dict[str, Any]:
    url = str(node.get("url") or "").strip()
    if not url:
        return {"ok": False, "error": "node url is required"}
    items = _read_json(_INVENTORY_FILE, [])
    if not isinstance(items, list):
        items = []
    entry = {
        "name": str(node.get("name") or url).strip(),
        "url": url,
        "mac": str(node.get("mac") or "").strip(),
        "role": str(node.get("role") or "auto").strip(),
        "ram_gb": float(node.get("ram_gb") or 0.0),
        "has_gpu": bool(node.get("has_gpu", False)),
        "token": str(node.get("token") or "").strip(),
        "updated_at": time.time(),
    }
    items = [x for x in items if x.get("url") != url]
    items.append(entry)
    _write_private_json(_INVENTORY_FILE, items)
    return {"ok": True, "saved": entry["name"], "count": len(items)}


def remove_inventory_node(url: str) -> dict[str, Any]:
    target = str(url or "").strip()
    items = _read_json(_INVENTORY_FILE, [])
    if not isinstance(items, list):
        items = []
    new_items = [x for x in items if x.get("url") != target]
    _write_private_json(_INVENTORY_FILE, new_items)
    return {"ok": True, "removed": len(items) - len(new_items), "count": len(new_items)}


def reconnect_inventory() -> dict[str, Any]:
    items = _read_json(_INVENTORY_FILE, [])
    if not isinstance(items, list):
        items = []
    results = []
    for n in items:
        url = str(n.get("url") or "")
        ok, lat = _nl._probe_tcp(url, timeout=0.6)
        results.append({"name": n.get("name"), "url": url, "online": ok, "latency_ms": lat, "link_type": _nl.classify_link(url)})
    online = sum(1 for r in results if r["online"])
    return {"ok": True, "total": len(results), "online": online, "nodes": results}


# --- #3 Live Cluster Benchmark & Weakest-Link Tuner ---
def benchmark_cluster(nodes: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    pool = nodes if nodes is not None else _read_json(_INVENTORY_FILE, [])
    if not isinstance(pool, list):
        pool = []
    scored = []
    weakest = None
    for n in pool:
        url = str(n.get("url") or "").strip()
        name = str(n.get("name") or url or "node")
        ram = float(n.get("ram_gb") or 0.0)
        has_gpu = bool(n.get("has_gpu", False))
        ltype = _nl.classify_link(url) if url else "lan"
        ok, lat = _nl._probe_tcp(url, timeout=0.6) if url else (False, None)
        base_score = 100.0 if has_gpu else min(65.0, 20.0 + ram * 2.5)
        link_bonus = 20.0 if ltype in ("usb_ncm", "direct_ethernet") else (10.0 if ltype == "lan" else 0.0)
        lat_pen = min(40.0, float(lat or 15.0) * 0.5) if ok else 50.0
        score = round(max(1.0, base_score + link_bonus - lat_pen), 1)
        rec_role = "primary_rpc" if (has_gpu or (ram >= 12.0 and ltype in ("usb_ncm", "direct_ethernet", "lan"))) else "background_helper"
        row = {
            "name": name,
            "url": url,
            "link_type": ltype,
            "online": ok,
            "latency_ms": lat,
            "score": score,
            "recommended_role": rec_role,
        }
        scored.append(row)
        if weakest is None or score < weakest["score"]:
            weakest = row
    scored.sort(key=lambda r: r["score"], reverse=True)
    return {
        "ok": True,
        "node_count": len(scored),
        "ranked_nodes": scored,
        "weakest_link": weakest,
        "tuning_tip": (
            f"Keep '{weakest['name']}' as background_helper to avoid slowing primary chat."
            if weakest and weakest["recommended_role"] == "background_helper"
            else "All nodes are well-matched for primary RPC chaining."
        ),
    }


# --- #4 Named Cluster Profiles ---
def list_profiles() -> dict[str, Any]:
    data = _read_json(_PROFILES_FILE, {})
    if not isinstance(data, dict):
        data = {}
    defaults = {
        "Solo Laptop": {"description": "Local machine only, zero network nodes.", "node_urls": [], "auto_wake": False},
        "Desk Stack": {"description": "Primary host + wired/USB desk accelerators.", "node_urls": [], "auto_wake": False},
        "Full Closet Stack": {"description": "All saved closet nodes with Wake-on-LAN.", "node_urls": [], "auto_wake": True},
    }
    merged = {**defaults, **data}
    return {"ok": True, "profiles": merged}


def save_profile(name: str, node_urls: list[str] | None = None, description: str = "", auto_wake: bool = False) -> dict[str, Any]:
    pname = str(name or "").strip()
    if not pname:
        return {"ok": False, "error": "profile name is required"}
    data = _read_json(_PROFILES_FILE, {})
    if not isinstance(data, dict):
        data = {}
    data[pname] = {
        "description": str(description or ""),
        "node_urls": [str(u).strip() for u in (node_urls or []) if str(u).strip()],
        "auto_wake": bool(auto_wake),
        "updated_at": time.time(),
    }
    _write_private_json(_PROFILES_FILE, data)
    return {"ok": True, "profile": pname, "count": len(data)}


def activate_profile(name: str) -> dict[str, Any]:
    profiles = list_profiles()["profiles"]
    pname = str(name or "").strip()
    if pname not in profiles:
        return {"ok": False, "error": f"Profile not found: {pname}"}
    prof = profiles[pname]
    woke = []
    if prof.get("auto_wake"):
        inv = _read_json(_INVENTORY_FILE, [])
        wanted = set(prof.get("node_urls") or [])
        for n in (inv if isinstance(inv, list) else []):
            if (not wanted or n.get("url") in wanted) and n.get("mac"):
                try:
                    woke.append(_co.send_wol_magic_packet(n["mac"]))
                except Exception as exc:
                    woke.append({"ok": False, "mac": n.get("mac"), "error": str(exc)[:100]})
    return {"ok": True, "active_profile": pname, "profile": prof, "wol_sent": woke}


# --- #6 Exportable Redacted Diagnostics Bundle ---
def _redact_text(s: str) -> str:
    s = re.sub(r"\b100\.(?:6[4-9]|[7-9]\d|1[0-1]\d|12[0-7])\.\d{1,3}\.\d{1,3}\b", "<tailscale-ip>", s)
    s = re.sub(r"/home/[^/\s]+", "/home/<user>", s)
    s = re.sub(r"/Users/[^/\s]+", "/Users/<user>", s)
    s = re.sub(r"C:\\Users\\[^\\\s]+", lambda _: r"C:\Users\<user>", s)
    return s


def build_diagnostics_bundle() -> dict[str, Any]:
    raw = {
        "schema": "gemma-diagnostics/1.0",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "version": "10.5.2",
        "os": platform.platform(),
        "python": platform.python_version(),
        "ui_mode": _bs.get_ui_mode().get("mode"),
        "model_recommendation": _bs.recommend_starter_models(),
        "wired_interfaces": _nl.detect_wired_interfaces(),
        "firewall": _bs.check_firewall_and_ports(),
        "inventory_count": list_inventory().get("count", 0),
        "profile_names": sorted(list_profiles()["profiles"].keys()),
    }
    redacted_json = _redact_text(json.dumps(raw, indent=2))
    return json.loads(redacted_json)


# --- #7 Zero-Config Backup & Restore ---
def export_backup() -> dict[str, Any]:
    inv = _read_json(_INVENTORY_FILE, [])
    profs = _read_json(_PROFILES_FILE, {})
    return {
        "schema": "gemma-suite-backup/1.0",
        "version": "10.5.2",
        "exported_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "ui_mode": _bs.get_ui_mode().get("mode", "pro"),
        "inventory": inv if isinstance(inv, list) else [],
        "profiles": profs if isinstance(profs, dict) else {},
    }


def restore_backup(bundle: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(bundle, dict) or bundle.get("schema") != "gemma-suite-backup/1.0":
        return {"ok": False, "error": "Invalid backup schema (expected gemma-suite-backup/1.0)"}
    restored = {}
    if bundle.get("ui_mode") in ("simple", "pro"):
        _bs.set_ui_mode(bundle["ui_mode"])
        restored["ui_mode"] = bundle["ui_mode"]
    if isinstance(bundle.get("inventory"), list):
        _write_private_json(_INVENTORY_FILE, bundle["inventory"])
        restored["inventory_count"] = len(bundle["inventory"])
    if isinstance(bundle.get("profiles"), dict):
        _write_private_json(_PROFILES_FILE, bundle["profiles"])
        restored["profiles_count"] = len(bundle["profiles"])
    return {"ok": True, "restored": restored}


# --- #5 OpenAI-Compatible /v1/ API Gateway Helpers ---
def openai_list_models(ollama_base: str = "http://127.0.0.1:11434") -> dict[str, Any]:
    models: list[dict[str, Any]] = []
    try:
        with urllib.request.urlopen(f"{ollama_base.rstrip('/')}/api/tags", timeout=3.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for m in data.get("models") or []:
            mid = str(m.get("name") or "")
            if mid:
                models.append({"id": mid, "object": "model", "created": int(time.time()), "owned_by": "gemma-suite"})
    except Exception:
        pass
    return {"object": "list", "data": models}


def openai_chat_proxy(payload: dict[str, Any], ollama_base: str = "http://127.0.0.1:11434") -> dict[str, Any]:
    url = f"{ollama_base.rstrip('/')}/v1/chat/completions"
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60.0) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        return {"error": {"message": f"Upstream backend unavailable: {exc}", "type": "gateway_error"}}
