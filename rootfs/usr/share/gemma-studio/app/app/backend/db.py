"""Ultra-lean SQLite persistence with persistent thread-local connection, chat tags, fork/edit, and backup/restore."""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

DATA_DIR = Path(
    os.environ.get("GEMMA_STUDIO_DATA_DIR", Path.home() / ".local" / "share" / "gemma-studio")
)
DB_PATH = DATA_DIR / "history.db"

_SETTINGS_MIGRATIONS: list[tuple[str, str]] = [
    ("web_access_enabled", "INTEGER NOT NULL DEFAULT 1"),
    ("google_suite_enabled", "INTEGER NOT NULL DEFAULT 1"),
    ("cad_tools_enabled", "INTEGER NOT NULL DEFAULT 1"),
    ("desktop_apps_enabled", "INTEGER NOT NULL DEFAULT 1"),
    ("auto_optimize", "INTEGER NOT NULL DEFAULT 1"),
    ("num_thread", "INTEGER"),
    ("num_ctx", "INTEGER"),
    ("num_batch", "INTEGER"),
    ("keep_alive", "TEXT NOT NULL DEFAULT '-1'"),
    ("top_p", "REAL"),
    ("top_k", "INTEGER"),
    ("repeat_penalty", "REAL"),
    ("num_predict", "INTEGER"),
    ("seed", "INTEGER"),
    ("stream_enabled", "INTEGER NOT NULL DEFAULT 1"),
    ("agent_mode", "TEXT NOT NULL DEFAULT 'quick'"),
    ("compute_mode", "TEXT NOT NULL DEFAULT 'auto'"),
]

_THREAD_LOCAL = threading.local()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _get_thread_conn() -> sqlite3.Connection:
    cur_path = str(DB_PATH)
    conn: sqlite3.Connection | None = getattr(_THREAD_LOCAL, "conn", None)
    if conn is not None and getattr(_THREAD_LOCAL, "path", None) == cur_path:
        try:
            conn.execute("SELECT 1")
            return conn
        except sqlite3.Error:
            pass
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript(
        "PRAGMA foreign_keys = ON; PRAGMA journal_mode = WAL; PRAGMA busy_timeout = 5000; "
        "PRAGMA synchronous = NORMAL; PRAGMA temp_store = MEMORY; PRAGMA cache_size = -4000;"
    )
    _THREAD_LOCAL.conn = conn
    _THREAD_LOCAL.path = cur_path
    return conn


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    conn = _get_thread_conn()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def init_db() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                model TEXT NOT NULL,
                tag TEXT NOT NULL DEFAULT 'General',
                pinned INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL DEFAULT '',
                thinking TEXT NOT NULL DEFAULT '',
                images_json TEXT NOT NULL DEFAULT '[]',
                tool_calls_json TEXT NOT NULL DEFAULT '[]',
                model TEXT NOT NULL DEFAULT '',
                metrics_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages(conversation_id, created_at);

            CREATE TABLE IF NOT EXISTS project_pins (
                tag TEXT PRIMARY KEY,
                folder_path TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS model_settings (
                model_name TEXT PRIMARY KEY,
                tools_enabled INTEGER NOT NULL DEFAULT 1,
                web_access_enabled INTEGER NOT NULL DEFAULT 1,
                google_suite_enabled INTEGER NOT NULL DEFAULT 1,
                cad_tools_enabled INTEGER NOT NULL DEFAULT 1,
                desktop_apps_enabled INTEGER NOT NULL DEFAULT 1,
                enabled_tools_json TEXT NOT NULL DEFAULT '[]',
                thinking_mode TEXT NOT NULL DEFAULT 'auto',
                auto_optimize INTEGER NOT NULL DEFAULT 1,
                num_thread INTEGER,
                num_ctx INTEGER,
                num_batch INTEGER,
                keep_alive TEXT NOT NULL DEFAULT '-1',
                system_prompt TEXT NOT NULL DEFAULT '',
                temperature REAL,
                top_p REAL,
                top_k INTEGER,
                repeat_penalty REAL,
                num_predict INTEGER,
                seed INTEGER,
                stream_enabled INTEGER NOT NULL DEFAULT 1,
                agent_mode TEXT NOT NULL DEFAULT 'quick',
                compute_mode TEXT NOT NULL DEFAULT 'auto',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS gemini_imports (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                source_type TEXT NOT NULL DEFAULT 'paste',
                source_ref TEXT NOT NULL DEFAULT '',
                content TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_gemini_imports_created ON gemini_imports(created_at DESC);

            CREATE TABLE IF NOT EXISTS memories (
                id TEXT PRIMARY KEY,
                category TEXT NOT NULL DEFAULT 'fact',
                content TEXT NOT NULL,
                pinned INTEGER NOT NULL DEFAULT 0,
                source TEXT NOT NULL DEFAULT 'manual',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_memories_updated ON memories(pinned DESC, updated_at DESC);
            """
        )
        conv_cols = {r["name"] for r in conn.execute("PRAGMA table_info(conversations)").fetchall()}
        if "tag" not in conv_cols:
            conn.execute("ALTER TABLE conversations ADD COLUMN tag TEXT NOT NULL DEFAULT 'General'")
        ms_cols = {r["name"] for r in conn.execute("PRAGMA table_info(model_settings)").fetchall()}
        for col, col_def in _SETTINGS_MIGRATIONS:
            if col not in ms_cols:
                conn.execute(f"ALTER TABLE model_settings ADD COLUMN {col} {col_def}")


# ---- Conversations ----

def list_conversations(search: str = "", tag: str = "") -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if tag.strip() and tag.strip().lower() != "all":
        clauses.append("c.tag = ?")
        params.append(tag.strip())
    if search.strip():
        like = f"%{search.strip()}%"
        clauses.append(
            "(c.title LIKE ? OR EXISTS (SELECT 1 FROM messages m2 WHERE m2.conversation_id = c.id AND m2.content LIKE ?))"
        )
        params.extend([like, like])
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_conn() as conn:
        rows = conn.execute(
            f"""
            SELECT c.*, COUNT(m.id) AS message_count
            FROM conversations c
            LEFT JOIN messages m ON m.conversation_id = c.id
            {where}
            GROUP BY c.id
            ORDER BY c.pinned DESC, c.updated_at DESC
            """,
            params,
        ).fetchall()
    return [dict(r) for r in rows]


def create_conversation(model: str, title: str = "New Chat", tag: str = "General") -> dict[str, Any]:
    cid = str(uuid.uuid4())
    now = _now_iso()
    clean_tag = tag.strip() or "General"
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO conversations (id, title, model, tag, pinned, created_at, updated_at) VALUES (?, ?, ?, ?, 0, ?, ?)",
            (cid, title, model, clean_tag, now, now),
        )
    return {
        "id": cid, "title": title, "model": model, "tag": clean_tag,
        "pinned": 0, "created_at": now, "updated_at": now, "message_count": 0,
    }


def get_conversation(cid: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM conversations WHERE id = ?", (cid,)).fetchone()
        if not row:
            return None
        conv = dict(row)
        msg_rows = conn.execute(
            "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC", (cid,)
        ).fetchall()
    conv["messages"] = [
        {
            "id": r["id"],
            "conversation_id": r["conversation_id"],
            "role": r["role"],
            "content": r["content"],
            "thinking": r["thinking"],
            "images": json.loads(r["images_json"] or "[]"),
            "tool_calls": json.loads(r["tool_calls_json"] or "[]"),
            "model": r["model"],
            "metrics": json.loads(r["metrics_json"] or "{}"),
            "created_at": r["created_at"],
        }
        for r in msg_rows
    ]
    return conv


def update_conversation(
    cid: str, *, title: str | None = None, model: str | None = None,
    pinned: bool | None = None, tag: str | None = None,
) -> dict[str, Any] | None:
    fields: list[str] = []
    params: list[Any] = []
    if title is not None:
        fields.append("title = ?")
        params.append(title.strip() or "Untitled Chat")
    if model is not None:
        fields.append("model = ?")
        params.append(model)
    if pinned is not None:
        fields.append("pinned = ?")
        params.append(1 if pinned else 0)
    if tag is not None:
        fields.append("tag = ?")
        params.append(tag.strip() or "General")
    if not fields:
        return get_conversation(cid)
    fields.append("updated_at = ?")
    params.extend([_now_iso(), cid])
    with get_conn() as conn:
        conn.execute(f"UPDATE conversations SET {', '.join(fields)} WHERE id = ?", params)
    return get_conversation(cid)


def delete_conversation(cid: str) -> bool:
    with get_conn() as conn:
        return conn.execute("DELETE FROM conversations WHERE id = ?", (cid,)).rowcount > 0


def fork_conversation(cid: str, up_to_message_id: str | None = None) -> dict[str, Any] | None:
    """Branch an existing conversation (all messages or up to a specific message) into a new chat."""
    orig = get_conversation(cid)
    if not orig:
        return None
    new_conv = create_conversation(
        model=orig["model"],
        title=f"{orig['title'][:44]} (Fork)",
        tag=orig.get("tag", "General"),
    )
    msgs = orig.get("messages") or []
    with get_conn() as conn:
        for m in msgs:
            conn.execute(
                """
                INSERT INTO messages (
                    id, conversation_id, role, content, thinking,
                    images_json, tool_calls_json, model, metrics_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid.uuid4()), new_conv["id"], m["role"], m["content"], m["thinking"],
                    json.dumps(m["images"]), json.dumps(m["tool_calls"]),
                    m["model"], json.dumps(m["metrics"]), m["created_at"],
                ),
            )
            if up_to_message_id and m["id"] == up_to_message_id:
                break
    return get_conversation(new_conv["id"])


def truncate_from_message(cid: str, message_id: str) -> bool:
    """Delete a message and all subsequent messages in a conversation (used for Edit & Re-run)."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT created_at FROM messages WHERE id = ? AND conversation_id = ?", (message_id, cid)
        ).fetchone()
        if not row:
            return False
        conn.execute(
            "DELETE FROM messages WHERE conversation_id = ? AND created_at >= ?",
            (cid, row["created_at"]),
        )
        return True


def delete_last_assistant_message(cid: str) -> bool:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM messages WHERE conversation_id = ? AND role = 'assistant' ORDER BY created_at DESC LIMIT 1",
            (cid,),
        ).fetchone()
        if not row:
            return False
        conn.execute("DELETE FROM messages WHERE id = ?", (row["id"],))
        return True


def add_message(
    conversation_id: str,
    role: str,
    content: str = "",
    *,
    thinking: str = "",
    images: list[str] | None = None,
    tool_calls: list[dict[str, Any]] | None = None,
    model: str = "",
    metrics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    mid = str(uuid.uuid4())
    now = _now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO messages (
                id, conversation_id, role, content, thinking,
                images_json, tool_calls_json, model, metrics_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                mid, conversation_id, role, content, thinking,
                json.dumps(images or []), json.dumps(tool_calls or []),
                model, json.dumps(metrics or {}), now,
            ),
        )
        conn.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (now, conversation_id))
    return {
        "id": mid, "conversation_id": conversation_id, "role": role, "content": content,
        "thinking": thinking, "images": images or [], "tool_calls": tool_calls or [],
        "model": model, "metrics": metrics or {}, "created_at": now,
    }


# ---- Per-Model Settings ----

def _row_to_settings(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "model_name": row["model_name"],
        "tools_enabled": bool(row["tools_enabled"]),
        "web_access_enabled": bool(row["web_access_enabled"]),
        "google_suite_enabled": bool(row["google_suite_enabled"]),
        "cad_tools_enabled": bool(row["cad_tools_enabled"]),
        "desktop_apps_enabled": bool(row["desktop_apps_enabled"]) if "desktop_apps_enabled" in row.keys() and row["desktop_apps_enabled"] is not None else True,
        "enabled_tools": json.loads(row["enabled_tools_json"] or "[]"),
        "thinking_mode": row["thinking_mode"] or "auto",
        "auto_optimize": bool(row["auto_optimize"]),
        "num_thread": row["num_thread"],
        "num_ctx": row["num_ctx"],
        "num_batch": row["num_batch"],
        "keep_alive": row["keep_alive"] if row["keep_alive"] is not None else "-1",
        "system_prompt": row["system_prompt"] or "",
        "temperature": row["temperature"],
        "top_p": row["top_p"],
        "top_k": row["top_k"],
        "repeat_penalty": row["repeat_penalty"],
        "num_predict": row["num_predict"],
        "seed": row["seed"],
        "stream_enabled": bool(row["stream_enabled"]) if row["stream_enabled"] is not None else True,
        "agent_mode": (row["agent_mode"] or "quick") if "agent_mode" in row.keys() else "quick",
        "compute_mode": (row["compute_mode"] or "auto") if "compute_mode" in row.keys() else "auto",
    }


def get_model_settings(model_name: str, default_tools: list[str]) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM model_settings WHERE model_name = ?", (model_name,)).fetchone()
    if not row:
        return {
            "model_name": model_name,
            "tools_enabled": True,
            "web_access_enabled": True,
            "google_suite_enabled": True,
            "cad_tools_enabled": True,
            "desktop_apps_enabled": True,
            "enabled_tools": list(default_tools),
            "thinking_mode": "auto",
            "auto_optimize": True,
            "num_thread": None,
            "num_ctx": None,
            "num_batch": None,
            "keep_alive": "-1",
            "system_prompt": "",
            "temperature": None,
            "top_p": None,
            "top_k": None,
            "repeat_penalty": None,
            "num_predict": None,
            "seed": None,
            "stream_enabled": True,
            "agent_mode": "quick",
            "compute_mode": "auto",
        }
    return _row_to_settings(row)


def save_model_settings(
    model_name: str,
    *,
    tools_enabled: bool = True,
    web_access_enabled: bool = True,
    google_suite_enabled: bool = True,
    cad_tools_enabled: bool = True,
    desktop_apps_enabled: bool = True,
    enabled_tools: list[str] | None = None,
    thinking_mode: str = "auto",
    auto_optimize: bool = True,
    num_thread: int | None = None,
    num_ctx: int | None = None,
    num_batch: int | None = None,
    keep_alive: str = "-1",
    system_prompt: str = "",
    temperature: float | None = None,
    top_p: float | None = None,
    top_k: int | None = None,
    repeat_penalty: float | None = None,
    num_predict: int | None = None,
    seed: int | None = None,
    stream_enabled: bool = True,
    agent_mode: str = "quick",
    compute_mode: str = "auto",
) -> dict[str, Any]:
    now = _now_iso()
    tools_list = list(enabled_tools or [])
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO model_settings (
                model_name, tools_enabled, web_access_enabled, google_suite_enabled,
                cad_tools_enabled, desktop_apps_enabled, enabled_tools_json, thinking_mode, auto_optimize,
                num_thread, num_ctx, num_batch, keep_alive, system_prompt,
                temperature, top_p, top_k, repeat_penalty, num_predict, seed,
                stream_enabled, agent_mode, compute_mode, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(model_name) DO UPDATE SET
                tools_enabled = excluded.tools_enabled,
                web_access_enabled = excluded.web_access_enabled,
                google_suite_enabled = excluded.google_suite_enabled,
                cad_tools_enabled = excluded.cad_tools_enabled,
                desktop_apps_enabled = excluded.desktop_apps_enabled,
                enabled_tools_json = excluded.enabled_tools_json,
                thinking_mode = excluded.thinking_mode,
                auto_optimize = excluded.auto_optimize,
                num_thread = excluded.num_thread,
                num_ctx = excluded.num_ctx,
                num_batch = excluded.num_batch,
                keep_alive = excluded.keep_alive,
                system_prompt = excluded.system_prompt,
                temperature = excluded.temperature,
                top_p = excluded.top_p,
                top_k = excluded.top_k,
                repeat_penalty = excluded.repeat_penalty,
                num_predict = excluded.num_predict,
                seed = excluded.seed,
                stream_enabled = excluded.stream_enabled,
                agent_mode = excluded.agent_mode,
                compute_mode = excluded.compute_mode,
                updated_at = excluded.updated_at
            """,
            (
                model_name,
                int(tools_enabled), int(web_access_enabled), int(google_suite_enabled),
                int(cad_tools_enabled), int(desktop_apps_enabled), json.dumps(tools_list), thinking_mode, int(auto_optimize),
                num_thread, num_ctx, num_batch, str(keep_alive or "-1"), system_prompt,
                temperature, top_p, top_k, repeat_penalty, num_predict, seed,
                int(stream_enabled), ("agent" if agent_mode == "agent" else "quick"), (compute_mode if compute_mode in ("auto", "gpu", "hybrid", "cpu") else "auto"), now,
            ),
        )
    return {
        "model_name": model_name,
        "tools_enabled": tools_enabled,
        "web_access_enabled": web_access_enabled,
        "google_suite_enabled": google_suite_enabled,
        "cad_tools_enabled": cad_tools_enabled,
        "desktop_apps_enabled": desktop_apps_enabled,
        "enabled_tools": tools_list,
        "thinking_mode": thinking_mode,
        "auto_optimize": auto_optimize,
        "num_thread": num_thread,
        "num_ctx": num_ctx,
        "num_batch": num_batch,
        "keep_alive": str(keep_alive or "-1"),
        "system_prompt": system_prompt,
        "temperature": temperature,
        "top_p": top_p,
        "top_k": top_k,
        "repeat_penalty": repeat_penalty,
        "num_predict": num_predict,
        "seed": seed,
        "stream_enabled": stream_enabled,
        "agent_mode": "agent" if agent_mode == "agent" else "quick",
        "compute_mode": compute_mode if compute_mode in ("auto", "gpu", "hybrid", "cpu") else "auto",
    }




# ---- Gemini Link Vault ----

def list_gemini_imports(search: str = "") -> list[dict[str, Any]]:
    with get_conn() as conn:
        if search.strip():
            like = f"%{search.strip()}%"
            rows = conn.execute(
                "SELECT * FROM gemini_imports WHERE title LIKE ? OR content LIKE ? OR source_ref LIKE ? ORDER BY created_at DESC",
                (like, like, like),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM gemini_imports ORDER BY created_at DESC").fetchall()
    return [dict(r) for r in rows]


def get_gemini_import(item_id: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM gemini_imports WHERE id = ?", (item_id,)).fetchone()
    return dict(row) if row else None


def add_gemini_import(title: str, source_type: str, source_ref: str, content: str) -> dict[str, Any]:
    gid = str(uuid.uuid4())[:10]
    now = _now_iso()
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO gemini_imports (id, title, source_type, source_ref, content, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (gid, title, source_type, source_ref, content, now),
        )
    return {"id": gid, "title": title, "source_type": source_type, "source_ref": source_ref, "content": content, "created_at": now}


def update_gemini_import_ref(item_id: str, source_ref: str, source_type: str) -> None:
    with get_conn() as conn:
        conn.execute("UPDATE gemini_imports SET source_ref = ?, source_type = ? WHERE id = ?", (source_ref, source_type, item_id))


def delete_gemini_import(item_id: str) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM gemini_imports WHERE id = ?", (item_id,))
    return cur.rowcount > 0


# ---- Full Backup & Restore ----

def export_backup() -> dict[str, Any]:
    with get_conn() as conn:
        convs = [dict(r) for r in conn.execute("SELECT * FROM conversations").fetchall()]
        msgs = [dict(r) for r in conn.execute("SELECT * FROM messages").fetchall()]
        ms = [dict(r) for r in conn.execute("SELECT * FROM model_settings").fetchall()]
        gi = [dict(r) for r in conn.execute("SELECT * FROM gemini_imports").fetchall()]
    return {
        "format": "gemma-studio-backup-v1",
        "exported_at": _now_iso(),
        "conversations": convs,
        "messages": msgs,
        "model_settings": ms,
        "gemini_imports": gi,
    }


def import_backup(data: dict[str, Any]) -> dict[str, int]:
    if data.get("format") != "gemma-studio-backup-v1":
        raise ValueError("Unrecognized backup file format.")
    c_count = m_count = s_count = 0
    with get_conn() as conn:
        for c in data.get("conversations") or []:
            conn.execute(
                """INSERT OR REPLACE INTO conversations (id, title, model, tag, pinned, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (c["id"], c["title"], c["model"], c.get("tag", "General"), int(c.get("pinned", 0)), c["created_at"], c["updated_at"]),
            )
            c_count += 1
        for m in data.get("messages") or []:
            conn.execute(
                """INSERT OR REPLACE INTO messages
                   (id, conversation_id, role, content, thinking, images_json, tool_calls_json, model, metrics_json, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    m["id"], m["conversation_id"], m["role"], m.get("content", ""), m.get("thinking", ""),
                    m.get("images_json", "[]"), m.get("tool_calls_json", "[]"),
                    m.get("model", ""), m.get("metrics_json", "{}"), m["created_at"],
                ),
            )
            m_count += 1
        for s in data.get("model_settings") or []:
            conn.execute(
                """INSERT OR REPLACE INTO model_settings
                   (model_name, tools_enabled, web_access_enabled, google_suite_enabled, cad_tools_enabled, desktop_apps_enabled,
                    enabled_tools_json, thinking_mode, auto_optimize, num_thread, num_ctx, num_batch,
                    keep_alive, system_prompt, temperature, top_p, top_k, repeat_penalty, num_predict,
                    seed, stream_enabled, agent_mode, compute_mode, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    s["model_name"], int(s.get("tools_enabled", 1)), int(s.get("web_access_enabled", 1)),
                    int(s.get("google_suite_enabled", 1)), int(s.get("cad_tools_enabled", 1)), int(s.get("desktop_apps_enabled", 1)),
                    s.get("enabled_tools_json", "[]"), s.get("thinking_mode", "auto"), int(s.get("auto_optimize", 1)),
                    s.get("num_thread"), s.get("num_ctx"), s.get("num_batch"), s.get("keep_alive", "-1"),
                    s.get("system_prompt", ""), s.get("temperature"), s.get("top_p"), s.get("top_k"),
                    s.get("repeat_penalty"), s.get("num_predict"), s.get("seed"),
                    int(s.get("stream_enabled", 1)), s.get("agent_mode", "quick"), s.get("compute_mode", "auto"), s.get("updated_at") or _now_iso(),
                ),
            )
            s_count += 1
        g_count = 0
        for g in data.get("gemini_imports") or []:
            conn.execute(
                "INSERT OR REPLACE INTO gemini_imports (id, title, source_type, source_ref, content, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (g["id"], g["title"], g.get("source_type", "paste"), g.get("source_ref", ""), g.get("content", ""), g.get("created_at") or _now_iso()),
            )
            g_count += 1
    return {"conversations": c_count, "messages": m_count, "model_settings": s_count, "gemini_imports": g_count}


DEFAULT_PROJECT_PINS: dict[str, tuple[str, str]] = {
    "CAD": ("~/Workspace/Gemma_CAD", "Parametric FreeCAD/Blender models, STL exports for 3D printing & slicers."),
    "Code": ("~/Workspace", "Local dev repos, Python scripts, and Android/Gradle projects."),
    "Workshop": ("~/Workspace", "Repair logs, schematics, diagnostics, and shop notes."),
}


def list_project_pins() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = {r["tag"]: dict(r) for r in conn.execute("SELECT tag, folder_path, notes, updated_at FROM project_pins").fetchall()}
    out = []
    for tag in ("General", "CAD", "Code", "Gemini", "Google", "Workshop"):
        if tag in rows:
            out.append(rows[tag])
        else:
            fp, nt = DEFAULT_PROJECT_PINS.get(tag, ("", ""))
            out.append({"tag": tag, "folder_path": fp, "notes": nt, "updated_at": ""})
    return out


def get_project_pin(tag: str) -> dict[str, Any] | None:
    if not tag:
        return None
    with get_conn() as conn:
        row = conn.execute("SELECT tag, folder_path, notes FROM project_pins WHERE tag = ?", (tag,)).fetchone()
    if row:
        d = dict(row)
        return d if (d["folder_path"] or d["notes"]) else None
    if tag in DEFAULT_PROJECT_PINS:
        fp, nt = DEFAULT_PROJECT_PINS[tag]
        return {"tag": tag, "folder_path": fp, "notes": nt}
    return None


def save_project_pin(tag: str, folder_path: str, notes: str) -> dict[str, Any]:
    now = _now_iso()
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO project_pins (tag, folder_path, notes, updated_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(tag) DO UPDATE SET folder_path = excluded.folder_path, notes = excluded.notes, updated_at = excluded.updated_at",
            (tag.strip(), folder_path.strip(), notes.strip(), now),
        )
    return {"tag": tag.strip(), "folder_path": folder_path.strip(), "notes": notes.strip(), "updated_at": now}


def optimize_db() -> dict[str, Any]:
    """Checkpoint WAL and run SQLite PRAGMA optimize + incremental vacuum."""
    try:
        conn = _get_thread_conn()
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        conn.execute("PRAGMA optimize")
        conn.commit()
        size_bytes = DB_PATH.stat().st_size if DB_PATH.exists() else 0
        return {"ok": True, "size_bytes": size_bytes}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


# ---- Persistent Long-Term Memory ----

def list_memories(search: str = "", category: str = "", limit: int = 200) -> list[dict[str, Any]]:
    q_parts: list[str] = []
    params: list[Any] = []
    if category and category != "all":
        q_parts.append("category = ?")
        params.append(category.strip().lower())
    if search.strip():
        like = f"%{search.strip()}%"
        q_parts.append("(content LIKE ? OR category LIKE ?)")
        params.extend([like, like])
    where = ("WHERE " + " AND ".join(q_parts)) if q_parts else ""
    params.append(int(limit))
    with get_conn() as conn:
        rows = conn.execute(
            f"SELECT * FROM memories {where} ORDER BY pinned DESC, updated_at DESC LIMIT ?",
            params,
        ).fetchall()
    return [
        {
            "id": r["id"],
            "category": r["category"],
            "content": r["content"],
            "pinned": bool(r["pinned"]),
            "source": r["source"],
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
        }
        for r in rows
    ]


def add_memory(content: str, category: str = "fact", pinned: bool = False, source: str = "manual") -> dict[str, Any]:
    clean = " ".join((content or "").strip().split())[:500]
    cat = (category or "fact").strip().lower()
    now = _now_iso()
    # Deduplicate near-identical entries (case-insensitive exact match)
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT * FROM memories WHERE lower(content) = lower(?) LIMIT 1",
            (clean,),
        ).fetchone()
        if existing:
            new_pin = 1 if (pinned or existing["pinned"]) else 0
            conn.execute(
                "UPDATE memories SET category = ?, pinned = ?, updated_at = ? WHERE id = ?",
                (cat, new_pin, now, existing["id"]),
            )
            return {
                "id": existing["id"],
                "category": cat,
                "content": existing["content"],
                "pinned": bool(new_pin),
                "source": existing["source"],
                "created_at": existing["created_at"],
                "updated_at": now,
                "updated_existing": True,
            }
        mid = uuid.uuid4().hex[:10]
        conn.execute(
            "INSERT INTO memories (id, category, content, pinned, source, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (mid, cat, clean, 1 if pinned else 0, source, now, now),
        )
    return {
        "id": mid,
        "category": cat,
        "content": clean,
        "pinned": bool(pinned),
        "source": source,
        "created_at": now,
        "updated_at": now,
    }


def update_memory(mem_id: str, *, content: str | None = None, category: str | None = None, pinned: bool | None = None) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM memories WHERE id = ?", (mem_id,)).fetchone()
        if not row:
            return None
        new_content = " ".join(content.strip().split())[:500] if content is not None and content.strip() else row["content"]
        new_cat = category.strip().lower() if category else row["category"]
        new_pin = (1 if pinned else 0) if pinned is not None else row["pinned"]
        now = _now_iso()
        conn.execute(
            "UPDATE memories SET content = ?, category = ?, pinned = ?, updated_at = ? WHERE id = ?",
            (new_content, new_cat, new_pin, now, mem_id),
        )
    return {
        "id": mem_id,
        "category": new_cat,
        "content": new_content,
        "pinned": bool(new_pin),
        "source": row["source"],
        "created_at": row["created_at"],
        "updated_at": now,
    }


def delete_memory(mem_id: str) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM memories WHERE id = ?", (mem_id,))
        return cur.rowcount > 0


def clear_memories() -> int:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM memories")
        return int(cur.rowcount or 0)
