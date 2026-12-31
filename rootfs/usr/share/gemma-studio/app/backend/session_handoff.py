"""Gemma Suite v12.3.4 — One-Tap Session Handoff (SQLite Delta Sync Across Desktop & Handheld)."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from pathlib import Path
from typing import Any

import httpx

HANDOFF_DB = Path.home() / ".local/share/gemma-studio/handoff_sync.db"


def _init_db() -> sqlite3.Connection:
    HANDOFF_DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(HANDOFF_DB))
    conn.execute(
        """CREATE TABLE IF NOT EXISTS handoff_sessions (
            session_id TEXT PRIMARY KEY,
            title TEXT,
            model TEXT,
            mode TEXT,
            messages_json TEXT,
            updated_at INTEGER,
            sha256 TEXT
        )"""
    )
    conn.commit()
    return conn


def export_session_delta(
    session_id: str,
    title: str = "Active Session",
    model: str = "gemma4:e4b",
    mode: str = "builder",
    messages: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    msgs = messages or []
    payload_str = json.dumps(msgs, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(payload_str.encode("utf-8")).hexdigest()
    now = int(time.time())
    conn = _init_db()
    try:
        conn.execute(
            "INSERT OR REPLACE INTO handoff_sessions VALUES (?, ?, ?, ?, ?, ?, ?)",
            (session_id, title, model, mode, payload_str, now, digest),
        )
        conn.commit()
    finally:
        conn.close()
    return {
        "ok": True,
        "session_id": session_id,
        "title": title,
        "model": model,
        "mode": mode,
        "message_count": len(msgs),
        "messages": msgs,
        "updated_at": now,
        "sha256": digest,
    }


def import_session_delta(bundle: dict[str, Any]) -> dict[str, Any]:
    sid = str(bundle.get("session_id") or "").strip()
    if not sid:
        return {"ok": False, "error": "Missing session_id in handoff delta."}
    msgs = bundle.get("messages") or []
    payload_str = json.dumps(msgs, sort_keys=True, separators=(",", ":"))
    actual_sha = hashlib.sha256(payload_str.encode("utf-8")).hexdigest()
    expected_sha = str(bundle.get("sha256") or "")
    if expected_sha and expected_sha != actual_sha:
        return {"ok": False, "error": "Session delta SHA-256 mismatch."}
    conn = _init_db()
    try:
        conn.execute(
            "INSERT OR REPLACE INTO handoff_sessions VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                sid,
                str(bundle.get("title") or "Handoff Session"),
                str(bundle.get("model") or "gemma4:e2b"),
                str(bundle.get("mode") or "quick"),
                payload_str,
                int(bundle.get("updated_at") or time.time()),
                actual_sha,
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return {"ok": True, "session_id": sid, "message_count": len(msgs), "sha256": actual_sha}


def list_handoff_sessions(limit: int = 10) -> dict[str, Any]:
    conn = _init_db()
    try:
        rows = conn.execute(
            "SELECT session_id, title, model, mode, updated_at, sha256 FROM handoff_sessions ORDER BY updated_at DESC LIMIT ?",
            (max(1, min(limit, 50)),),
        ).fetchall()
    finally:
        conn.close()
    return {
        "ok": True,
        "sessions": [
            {"session_id": r[0], "title": r[1], "model": r[2], "mode": r[3], "updated_at": r[4], "sha256": r[5]}
            for r in rows
        ],
    }


async def push_session_to_peer(peer_url: str, bundle: dict[str, Any]) -> dict[str, Any]:
    peer = (peer_url or "").strip().rstrip("/")
    if not peer:
        return {"ok": False, "error": "Missing peer_url."}
    if not peer.startswith(("http://", "https://")):
        peer = "http://" + peer
    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            r = await client.post(f"{peer}/api/handoff/import", json=bundle)
            return {"ok": r.status_code < 400, "peer": peer, "status": r.status_code}
    except Exception as exc:
        return {"ok": False, "peer": peer, "error": str(exc)}
