"""One-Click Backup & Restore Vault for Gemma Studio (Chats, Memories, Themes & Prefs).

Supports:
1. Local .zip snapshot download
2. Direct save to ~/Workspace/Gemma_Backups (SyncThing-ready)
3. Direct upload to connected Google Drive (if Google Workspace is linked)
4. Safe 1-click Restore from any Gemma Studio backup .zip (preserving current DB as .bak)
"""

from __future__ import annotations

import io
import json
import os
import shutil
import sqlite3
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any

from . import db, integrations_google

BACKUP_FILES = (
    "theme_prefs.json",
    "smart_prefs.json",
    "app_overrides.json",
    "update_config.json",
    "folder_rag_index.json",
)

SYNCTHING_BACKUP_DIR = Path(
    os.environ.get("GEMMA_BACKUP_DIR", str(Path.home() / "Workspace" / "Gemma_Backups"))
)


def create_backup_bytes() -> tuple[str, bytes, dict[str, Any]]:
    """Build a consistent SQLite + settings backup ZIP in memory."""
    ts = time.strftime("%Y%m%d-%H%M%S")
    fname = f"gemma-studio-backup-{ts}.zip"
    included: list[str] = []

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        # Safe online SQLite backup so WAL transactions are cleanly flushed
        if db.DB_PATH.is_file():
            with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tf:
                tmp_db = Path(tf.name)
            try:
                src_conn = sqlite3.connect(str(db.DB_PATH), timeout=15.0)
                dst_conn = sqlite3.connect(str(tmp_db))
                src_conn.backup(dst_conn)
                dst_conn.close()
                src_conn.close()
                zf.write(tmp_db, "gemma_studio.db")
                included.append("gemma_studio.db")
            finally:
                tmp_db.unlink(missing_ok=True)

        for name in BACKUP_FILES:
            p = db.DATA_DIR / name
            if p.is_file():
                zf.write(p, name)
                included.append(name)

        manifest = {
            "app": "Gemma Studio",
            "version": (Path(__file__).resolve().parents[1] / "VERSION").read_text(encoding="utf-8").strip() if (Path(__file__).resolve().parents[1] / "VERSION").is_file() else "10.5.2",
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "files": included,
            "memories_count": len(db.list_memories(limit=500)),
            "conversations_count": len(db.list_conversations()),
        }
        zf.writestr("backup_manifest.json", json.dumps(manifest, indent=2))

    return fname, buf.getvalue(), manifest


def save_backup_to_syncthing() -> dict[str, Any]:
    SYNCTHING_BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    fname, raw, manifest = create_backup_bytes()
    target = SYNCTHING_BACKUP_DIR / fname
    target.write_bytes(raw)
    return {"ok": True, "path": str(target), "filename": fname, "size_kb": round(len(raw) / 1024, 1), "manifest": manifest}


def upload_backup_to_drive() -> dict[str, Any]:
    if not integrations_google.TOKEN_PATH.exists():
        raise ValueError("Google Workspace is not connected yet. Connect Google in Accounts & Cloud first.")
    creds = integrations_google._load_credentials()
    if not creds:
        raise ValueError("Google OAuth token is unavailable. Reconnect Google in Accounts & Cloud.")

    from googleapiclient.discovery import build  # type: ignore
    from googleapiclient.http import MediaIoBaseUpload  # type: ignore

    fname, raw, manifest = create_backup_bytes()
    svc = build("drive", "v3", credentials=creds, cache_discovery=False)

    # Reuse or create Gemma_Studio_Backups folder
    q = "mimeType='application/vnd.google-apps.folder' and name='Gemma_Studio_Backups' and trashed=false"
    res = svc.files().list(q=q, pageSize=1, fields="files(id, name)").execute()
    folders = res.get("files") or []
    if folders:
        folder_id = folders[0]["id"]
    else:
        created = svc.files().create(
            body={"name": "Gemma_Studio_Backups", "mimeType": "application/vnd.google-apps.folder"},
            fields="id",
        ).execute()
        folder_id = created["id"]

    media = MediaIoBaseUpload(io.BytesIO(raw), mimetype="application/zip", resumable=False)
    uploaded = svc.files().create(
        body={"name": fname, "parents": [folder_id]},
        media_body=media,
        fields="id, name, webViewLink",
    ).execute()
    return {
        "ok": True,
        "filename": fname,
        "size_kb": round(len(raw) / 1024, 1),
        "drive_link": uploaded.get("webViewLink", ""),
        "manifest": manifest,
    }


def restore_backup_bytes(raw_bytes: bytes) -> dict[str, Any]:
    restored: list[str] = []
    db.DATA_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(raw_bytes), "r") as zf:
        names = set(zf.namelist())
        if "gemma_studio.db" not in names and not any(f in names for f in BACKUP_FILES):
            raise ValueError("This file is not a valid Gemma Studio backup archive.")

        if "gemma_studio.db" in names:
            if db.DB_PATH.is_file():
                shutil.copy2(db.DB_PATH, db.DATA_DIR / "gemma_studio.db.pre-restore.bak")
            # Close thread-local connection before replacing DB file
            conn = getattr(db._THREAD_LOCAL, "conn", None)
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
                db._THREAD_LOCAL.conn = None
            (db.DATA_DIR / "gemma_studio.db-wal").unlink(missing_ok=True)
            (db.DATA_DIR / "gemma_studio.db-shm").unlink(missing_ok=True)
            db.DB_PATH.write_bytes(zf.read("gemma_studio.db"))
            db.init_db()
            restored.append("gemma_studio.db")

        for name in BACKUP_FILES:
            if name in names:
                (db.DATA_DIR / name).write_bytes(zf.read(name))
                restored.append(name)

    return {"ok": True, "restored": restored}
