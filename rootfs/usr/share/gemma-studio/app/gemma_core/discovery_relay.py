"""Gemma Suite v12.3.4 — Cross-VLAN mDNS & UDP 48420 Unicast Discovery Relay."""
from __future__ import annotations

import json
import socket
import time
from pathlib import Path
from typing import Any

DISCOVERY_PORT = 48420
RELAY_CFG_PATH = Path.home() / ".config/gemma-suite/discovery-relays.json"
BEACON_MAGIC = b"GEMMA_DISCOVER_V11"


def _load_cfg(cfg_path: Path | None = None) -> dict[str, Any]:
    p = cfg_path or RELAY_CFG_PATH
    if p.is_file():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("targets"), list):
                return data
        except Exception:
            pass
    return {
        "schema_version": "2.3",
        "udp_port": DISCOVERY_PORT,
        "targets": [
            {"host": "10.88.0.2", "port": DISCOVERY_PORT, "label": "USB-C Direct Dock (Thor)", "builtin": True},
        ],
        "last_relay_ts": 0,
    }


def _save_cfg(cfg: dict[str, Any], cfg_path: Path | None = None) -> None:
    p = cfg_path or RELAY_CFG_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")


def list_relay_targets(cfg_path: Path | None = None) -> dict[str, Any]:
    cfg = _load_cfg(cfg_path)
    return {
        "ok": True,
        "udp_port": int(cfg.get("udp_port", DISCOVERY_PORT)),
        "count": len(cfg["targets"]),
        "targets": cfg["targets"],
        "last_relay_ts": int(cfg.get("last_relay_ts") or 0),
    }


def add_relay_target(
    host: str,
    port: int = DISCOVERY_PORT,
    label: str = "",
    cfg_path: Path | None = None,
) -> dict[str, Any]:
    clean_host = (host or "").strip()
    if not clean_host or any(ch.isspace() for ch in clean_host):
        return {"ok": False, "error": "Invalid relay host."}
    clean_port = max(1, min(65535, int(port or DISCOVERY_PORT)))
    cfg = _load_cfg(cfg_path)
    updated = False
    for item in cfg["targets"]:
        if item.get("host") == clean_host:
            item["port"] = clean_port
            if label:
                item["label"] = label.strip()
            updated = True
            break
    if not updated:
        cfg["targets"].append({
            "host": clean_host,
            "port": clean_port,
            "label": (label or f"VLAN Peer {clean_host}").strip(),
            "builtin": False,
        })
    _save_cfg(cfg, cfg_path)
    return {"ok": True, "updated": updated, "targets": cfg["targets"]}


def remove_relay_target(host: str, cfg_path: Path | None = None) -> dict[str, Any]:
    clean_host = (host or "").strip()
    cfg = _load_cfg(cfg_path)
    before = len(cfg["targets"])
    cfg["targets"] = [t for t in cfg["targets"] if t.get("host") != clean_host]
    removed = len(cfg["targets"]) < before
    if removed:
        _save_cfg(cfg, cfg_path)
    return {"ok": True, "removed": removed, "targets": cfg["targets"]}


def relay_beacon_packet(
    payload: dict[str, Any],
    targets: list[dict[str, Any]] | None = None,
    cfg_path: Path | None = None,
) -> dict[str, Any]:
    """Forward a discovery beacon unicast to cross-VLAN peers with hop-count loop guard."""
    hop = int(payload.get("relay_hop") or 0)
    if hop >= 1:
        return {"ok": True, "forwarded": 0, "skipped_loop": True}
    cfg = _load_cfg(cfg_path)
    dests = targets if targets is not None else cfg["targets"]
    out_pkt = dict(payload)
    out_pkt["relay_hop"] = hop + 1
    out_pkt["relayed_at"] = int(time.time())
    raw = json.dumps(out_pkt).encode("utf-8")
    sent = 0
    errors: list[str] = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(0.25)
            for t in dests:
                h = str(t.get("host") or "").strip()
                p = int(t.get("port") or DISCOVERY_PORT)
                if not h:
                    continue
                try:
                    sock.sendto(raw, (h, p))
                    sent += 1
                except OSError as exc:
                    errors.append(f"{h}:{p} ({exc})")
    except OSError as exc:
        errors.append(str(exc))
    cfg["last_relay_ts"] = int(time.time())
    _save_cfg(cfg, cfg_path)
    return {"ok": True, "forwarded": sent, "errors": errors}


def send_unicast_discovery_probe(
    timeout: float = 0.45,
    extra_hosts: list[str] | None = None,
    cfg_path: Path | None = None,
) -> dict[str, Any]:
    """Send unicast UDP 48420 discovery probes across configured VLAN / Tailscale peers."""
    cfg = _load_cfg(cfg_path)
    dests: list[tuple[str, int]] = [
        (str(t["host"]), int(t.get("port") or DISCOVERY_PORT))
        for t in cfg["targets"]
        if t.get("host")
    ]
    for h in extra_hosts or []:
        ch = (h or "").strip()
        if ch and all(ch != d[0] for d in dests):
            dests.append((ch, DISCOVERY_PORT))

    peers: list[dict[str, Any]] = []
    probed = 0
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(max(0.1, min(2.0, float(timeout))))
            for h, p in dests:
                try:
                    sock.sendto(BEACON_MAGIC, (h, p))
                    probed += 1
                except OSError:
                    continue
            deadline = time.monotonic() + max(0.1, min(2.0, float(timeout)))
            while time.monotonic() < deadline:
                rem = deadline - time.monotonic()
                if rem <= 0:
                    break
                sock.settimeout(rem)
                try:
                    data, addr = sock.recvfrom(4096)
                except (socket.timeout, OSError):
                    break
                try:
                    parsed = json.loads(data.decode("utf-8", errors="ignore"))
                except Exception:
                    parsed = {"raw": data.decode("utf-8", errors="ignore")[:160]}
                peers.append({"ip": addr[0], "port": addr[1], "info": parsed})
    except OSError as exc:
        return {"ok": False, "error": str(exc), "probed": probed, "peers": peers}

    cfg["last_relay_ts"] = int(time.time())
    _save_cfg(cfg, cfg_path)
    return {"ok": True, "probed": probed, "found": len(peers), "peers": peers}
