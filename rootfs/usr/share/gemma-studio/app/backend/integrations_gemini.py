"""Gemini Link — Import, sync, search, and reference Gemini chats directly inside Gemma Studio.

Supports 4 frictionless workflows for on-the-go Gemini -> local Gemma continuity:
1. Paste a Gemini share link (https://g.co/gemini/share/... or https://gemini.google.com/share/...)
2. Pull Gemini chats exported via Gemini's built-in "Export to Docs" from connected Google Drive
3. Auto-sync ~/Workspace/Gemini_Inbox (synced from Pixel via SyncThing) or upload .md/.txt/.html/.json (incl. Google Takeout)
4. Quick paste / Wayland clipboard capture straight into the searchable local Gemini Vault
"""

from __future__ import annotations

import html
import json
import os
import re
from pathlib import Path
from typing import Any

import httpx

from . import db, integrations_google

GEMINI_INBOX_DIR = Path(
    os.environ.get("GEMMA_GEMINI_INBOX", Path.home() / "Workspace" / "Gemini_Inbox")
)

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

GEMINI_LINK_TOOL_IDS = {"gemini_link_search", "gemini_link_read"}

GEMINI_LINK_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "id": "gemini_link_search",
        "label": "Search Linked Gemini Chats",
        "category": "gemini",
        "description": "Search your imported Gemini chats (share links, Export-to-Docs, and ~/Workspace/Gemini_Inbox).",
        "schema": {
            "type": "function",
            "function": {
                "name": "gemini_link_search",
                "description": "Search imported Gemini chats and ~/Workspace/Gemini_Inbox notes from the user's on-the-go Gemini sessions.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Keywords or topic to search across imported Gemini chats (leave empty to list recent imports)."},
                    },
                },
            },
        },
    },
    {
        "id": "gemini_link_read",
        "label": "Read Linked Gemini Chat",
        "category": "gemini",
        "description": "Read the full content of an imported Gemini chat by its ID or title so Gemma can continue the work.",
        "schema": {
            "type": "function",
            "function": {
                "name": "gemini_link_read",
                "description": "Read the full text of a specific imported Gemini chat from the local Gemini Vault.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "item_id": {"type": "string", "description": "ID or exact/partial title of the imported Gemini chat."},
                    },
                    "required": ["item_id"],
                },
            },
        },
    },
]


def _clean_html_to_text(raw_html: str) -> tuple[str, str]:
    """Extract a clean title and readable body text from an HTML page or Takeout export."""
    title_m = re.search(r"<title[^>]*>(.*?)</title>", raw_html, flags=re.S | re.I)
    title = html.unescape(re.sub(r"\s+", " ", title_m.group(1))).strip() if title_m else "Gemini Chat"
    title = re.sub(r"\s*[-–|]\s*Gemini\s*$", "", title, flags=re.I).strip() or "Gemini Chat"

    cleaned = re.sub(r"<(script|style|noscript|svg|head)[^>]*>.*?</\1>", " ", raw_html, flags=re.S | re.I)
    cleaned = re.sub(r"<(br|p|div|li|h[1-6]|tr)[^>]*>", "\n", cleaned, flags=re.I)
    cleaned = html.unescape(re.sub(r"<[^>]+>", " ", cleaned))
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in cleaned.splitlines()]
    text = "\n".join(ln for ln in lines if ln)
    return title, text


def _parse_json_export(raw_text: str, fallback_title: str) -> tuple[str, str]:
    """Parse Google Takeout Gemini JSON or generic conversation JSON into clean readable text."""
    data = json.loads(raw_text)
    if isinstance(data, list):
        entries = []
        for item in data[:40]:
            if isinstance(item, dict):
                t = item.get("title") or item.get("header") or ""
                ts = item.get("time") or ""
                sub = item.get("safeHtmlItem") or item.get("subtitles") or []
                body = ""
                if isinstance(sub, list):
                    body = " ".join(
                        (s.get("html") or s.get("name") or "") if isinstance(s, dict) else str(s)
                        for s in sub
                    )
                    _, body = _clean_html_to_text(body) if "<" in body else ("", body)
                elif isinstance(item.get("content"), str):
                    body = item["content"]
                if t or body:
                    entries.append(f"[{ts}] {t}\n{body}".strip())
        return fallback_title, "\n\n---\n\n".join(entries) or raw_text[:12000]
    if isinstance(data, dict):
        title = str(data.get("title") or fallback_title)
        if isinstance(data.get("messages"), list):
            lines = [f"{m.get('role', 'msg').upper()}: {m.get('content', '')}" for m in data["messages"] if isinstance(m, dict)]
            return title, "\n\n".join(lines)
        return title, json.dumps(data, indent=2)[:12000]
    return fallback_title, raw_text[:12000]


async def import_from_share_url(url: str, custom_title: str = "") -> dict[str, Any]:
    """Fetch a public Gemini share link and store its extracted conversation in the local Gemini Vault."""
    u = url.strip()
    if not u.startswith(("https://g.co/gemini/share/", "https://gemini.google.com/share/", "http://", "https://")):
        raise ValueError("Paste a valid Gemini share link (e.g. https://g.co/gemini/share/...) or URL.")
    async with httpx.AsyncClient(
        timeout=15.0,
        follow_redirects=True,
        headers={"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"},
    ) as client:
        r = await client.get(u)
        r.raise_for_status()
        raw = r.text

    title, text = _clean_html_to_text(raw)
    if custom_title.strip():
        title = custom_title.strip()
    if len(text) < 40:
        raise ValueError(
            "This share link rendered dynamically without public text. "
            "Use Gemini's 'Export to Docs' button or copy/paste the chat into Quick Paste instead."
        )
    return db.add_gemini_import(
        title=title[:120],
        source_type="share_link",
        source_ref=u,
        content=text[:40000],
    )


def import_from_text(title: str, content: str, source_type: str = "paste", source_ref: str = "") -> dict[str, Any]:
    clean_content = content.strip()
    if not clean_content:
        raise ValueError("Content cannot be empty.")
    clean_title = title.strip() or " ".join(clean_content.splitlines()[0].split())[:60] or "Gemini Chat"
    return db.add_gemini_import(
        title=clean_title[:120],
        source_type=source_type,
        source_ref=source_ref,
        content=clean_content[:40000],
    )


def import_from_file_bytes(filename: str, raw_bytes: bytes) -> dict[str, Any]:
    stem = Path(filename or "gemini_chat").stem.replace("_", " ").replace("-", " ").strip() or "Gemini Chat"
    ext = Path(filename or "").suffix.lower()
    raw_text = raw_bytes.decode("utf-8", errors="replace")
    if ext in (".html", ".htm"):
        title, text = _clean_html_to_text(raw_text)
        source_type = "takeout" if "myactivity" in filename.lower() else "file"
    elif ext == ".json":
        title, text = _parse_json_export(raw_text, stem)
        source_type = "takeout" if "myactivity" in filename.lower() else "file"
    else:
        title, text = stem, raw_text.strip()
        source_type = "file"
    if not text.strip():
        raise ValueError(f"Could not extract readable text from {filename}.")
    return db.add_gemini_import(
        title=title[:120],
        source_type=source_type,
        source_ref=filename,
        content=text[:40000],
    )


def sync_gemini_inbox() -> dict[str, Any]:
    """Auto-scan ~/Workspace/Gemini_Inbox (SyncThing folder) and import any new files."""
    GEMINI_INBOX_DIR.mkdir(parents=True, exist_ok=True)
    existing_refs = {it["source_ref"] for it in db.list_gemini_imports()}
    imported: list[str] = []
    for f in sorted(GEMINI_INBOX_DIR.iterdir()):
        if not f.is_file() or f.suffix.lower() not in (".md", ".txt", ".html", ".htm", ".json"):
            continue
        ref = str(f.resolve())
        if ref in existing_refs:
            continue
        try:
            raw = f.read_bytes()
            item = import_from_file_bytes(f.name, raw)
            # Update source_ref to resolved path for deduplication
            db.update_gemini_import_ref(item["id"], ref, "inbox_file")
            imported.append(f.name)
        except Exception:
            continue
    return {
        "inbox_dir": str(GEMINI_INBOX_DIR),
        "newly_imported": imported,
        "total_vault": len(db.list_gemini_imports()),
    }


def list_gemini_drive_docs(query: str = "") -> list[dict[str, Any]]:
    """List Google Docs in connected Google Drive (great for Gemini's 'Export to Docs' button)."""
    if not integrations_google.TOKEN_PATH.exists():
        return []
    creds = integrations_google._load_credentials()
    if not creds:
        return []
    from googleapiclient.discovery import build  # type: ignore

    svc = build("drive", "v3", credentials=creds, cache_discovery=False)
    q_parts = ["mimeType='application/vnd.google-apps.document'", "trashed=false"]
    if query.strip():
        safe = query.strip().replace("'", "\\'")
        q_parts.append(f"(name contains '{safe}' or fullText contains '{safe}')")
    res = svc.files().list(
        q=" and ".join(q_parts),
        pageSize=20,
        orderBy="modifiedTime desc",
        fields="files(id, name, modifiedTime, webViewLink)",
    ).execute()
    return res.get("files") or []


def import_google_doc(doc_id: str, doc_title: str = "") -> dict[str, Any]:
    """Pull a Gemini-exported Google Doc straight into the local Gemini Vault."""
    text = integrations_google.execute_google_tool("google_docs_read", {"document_id": doc_id})
    if text.startswith(("Google ", "Google Docs error")):
        raise ValueError(text)
    title = doc_title.strip() or f"Google Doc ({doc_id[:8]})"
    return db.add_gemini_import(
        title=title[:120],
        source_type="google_doc",
        source_ref=f"https://docs.google.com/document/d/{doc_id}/edit",
        content=text[:40000],
    )


def execute_gemini_link_tool(name: str, args: dict[str, Any]) -> str:
    # Always quietly sync ~/Workspace/Gemini_Inbox first so Pixel/SyncThing drops are instant
    sync_gemini_inbox()

    if name == "gemini_link_search":
        q = str(args.get("query", "")).strip()
        items = db.list_gemini_imports(search=q)
        if not items:
            return (
                f"No imported Gemini chats matched '{q}'. "
                f"Drop files into {GEMINI_INBOX_DIR} or import via the Gemini Link tab."
            )
        lines = []
        for it in items[:15]:
            snip = " ".join((it.get("content") or "").split())[:180]
            lines.append(
                f"- [{it['id']}] {it['title']} ({it['source_type']}, {it['created_at'][:10]})\n"
                f"  Preview: {snip}…"
            )
        return "Linked Gemini Chats:\n" + "\n".join(lines)

    if name == "gemini_link_read":
        key = str(args.get("item_id", "")).strip()
        if not key:
            return "Provide an item_id or title from gemini_link_search."
        item = db.get_gemini_import(key)
        if not item:
            # Fuzzy title match fallback
            matches = db.list_gemini_imports(search=key)
            item = matches[0] if matches else None
        if not item:
            return f"No linked Gemini chat found for '{key}'."
        body = item.get("content") or ""
        if len(body) > 12000:
            body = body[:12000] + "\n... [truncated at 12 KB]"
        return (
            f"Title: {item['title']}\n"
            f"Source: {item['source_type']} ({item.get('source_ref') or 'local'})\n"
            f"Imported: {item['created_at']}\n\n{body}"
        )

    return f"Unknown Gemini Link tool: {name}"
