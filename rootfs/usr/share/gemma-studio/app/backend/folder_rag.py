"""On-Demand Local Folder Indexer ('Chat with a Folder') — zero background daemon.

Indexes text, code, markdown, CSV, and optional PDF files inside user-selected folders ONLY when
the user clicks 'Index Folder'. Uses fast TF-IDF / BM25-style keyword chunk retrieval so both
local Ollama Gemma and Cloud Gemini can cite exact local files with zero RAM bloat.
"""

from __future__ import annotations

import json
import math
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any

from . import db

FOLDER_INDEX_PATH = db.DATA_DIR / "folder_rag_index.json"

ALLOWED_EXTS = {
    ".md", ".txt", ".py", ".js", ".ts", ".jsx", ".tsx", ".json", ".yaml", ".yml",
    ".toml", ".ini", ".cfg", ".conf", ".sh", ".bash", ".html", ".css", ".sql",
    ".csv", ".c", ".h", ".cpp", ".hpp", ".rs", ".go", ".java", ".scad", ".gcode",
    ".pdf",
}
SKIP_DIRS = {
    ".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build",
    ".cache", ".idea", ".vscode", "target", ".mypy_cache", ".pytest_cache",
}
_STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "from", "have", "what", "when",
    "where", "which", "about", "into", "your", "their", "there", "here", "would",
    "could", "should", "just", "like", "make", "want", "need", "help", "please",
    "using", "used", "does", "will", "been", "being", "some", "file", "folder",
}

FOLDER_TOOL_IDS = {"folder_search"}
FOLDER_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "id": "folder_search",
        "label": "Search Indexed Project Folders",
        "category": "folder",
        "description": "Search your on-demand indexed local folders (manuals, code repos, 3D print notes, PDFs) and return exact cited excerpts.",
        "schema": {
            "type": "function",
            "function": {
                "name": "folder_search",
                "description": "Search indexed local project folders for relevant passages, code, or documentation with file paths.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Keywords, symbol name, or question to search in indexed folders."},
                        "folder_id": {"type": "string", "description": "Optional specific folder ID (omit to search all active indexed folders)."},
                    },
                    "required": ["query"],
                },
            },
        },
    },
]


def _load_store() -> dict[str, Any]:
    if FOLDER_INDEX_PATH.is_file():
        try:
            data = json.loads(FOLDER_INDEX_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("folders"), list):
                return data
        except Exception:
            pass
    return {"folders": [], "chunks": []}


def _save_store(store: dict[str, Any]) -> None:
    db.DATA_DIR.mkdir(parents=True, exist_ok=True)
    FOLDER_INDEX_PATH.write_text(json.dumps(store), encoding="utf-8")


def _extract_file_text(path: Path) -> str:
    ext = path.suffix.lower()
    if ext == ".pdf":
        try:
            from pypdf import PdfReader  # type: ignore

            reader = PdfReader(str(path))
            parts = []
            for idx, page in enumerate(reader.pages[:60]):
                txt = (page.extract_text() or "").strip()
                if txt:
                    parts.append(f"[Page {idx + 1}] {txt}")
            return "\n".join(parts)[:120000]
        except Exception:
            return ""
    try:
        return path.read_text(encoding="utf-8", errors="replace")[:120000]
    except Exception:
        return ""


def _chunk_text(text: str, chunk_size: int = 900, overlap: int = 120) -> list[str]:
    clean = re.sub(r"\r\n?", "\n", text or "").strip()
    if not clean:
        return []
    chunks: list[str] = []
    start = 0
    n = len(clean)
    while start < n and len(chunks) < 40:
        end = min(n, start + chunk_size)
        if end < n:
            nl = clean.rfind("\n", start + int(chunk_size * 0.6), end)
            if nl > start:
                end = nl
        piece = clean[start:end].strip()
        if len(piece) >= 24:
            chunks.append(piece)
        if end >= n:
            break
        start = max(end - overlap, start + 200)
    return chunks


def _tokenize(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9_]{3,}", (text or "").lower()) if w not in _STOPWORDS]


def list_folders() -> list[dict[str, Any]]:
    return _load_store().get("folders", [])


def index_folder(folder_path: str, max_files: int = 180) -> dict[str, Any]:
    raw_p = os.path.expanduser((folder_path or "").strip())
    root = Path(raw_p).resolve()
    if not root.is_dir():
        raise ValueError(f"Folder not found: {raw_p}")

    store = _load_store()
    # Replace existing entry for same path
    existing = next((f for f in store["folders"] if f.get("path") == str(root)), None)
    fid = existing["id"] if existing else uuid.uuid4().hex[:8]
    store["folders"] = [f for f in store["folders"] if f.get("id") != fid]
    store["chunks"] = [c for c in store["chunks"] if c.get("folder_id") != fid]

    new_chunks: list[dict[str, Any]] = []
    files_indexed = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in sorted(dirnames) if d not in SKIP_DIRS and not d.startswith(".")]
        for fname in sorted(filenames):
            if files_indexed >= max_files:
                break
            fp = Path(dirpath) / fname
            if fp.suffix.lower() not in ALLOWED_EXTS:
                continue
            try:
                if fp.stat().st_size > 2_500_000:
                    continue
            except OSError:
                continue
            txt = _extract_file_text(fp)
            if not txt.strip():
                continue
            rel = str(fp.relative_to(root))
            pieces = _chunk_text(txt)
            for idx, piece in enumerate(pieces):
                new_chunks.append({
                    "folder_id": fid,
                    "file": rel,
                    "chunk_idx": idx,
                    "text": piece,
                })
            if pieces:
                files_indexed += 1
        if files_indexed >= max_files:
            break

    meta = {
        "id": fid,
        "name": root.name or str(root),
        "path": str(root),
        "active": True,
        "files_count": files_indexed,
        "chunks_count": len(new_chunks),
        "indexed_at": time.strftime("%Y-%m-%d %H:%M"),
    }
    store["folders"].insert(0, meta)
    store["chunks"].extend(new_chunks)
    _save_store(store)
    return meta


def toggle_folder(folder_id: str, active: bool) -> dict[str, Any] | None:
    store = _load_store()
    for f in store["folders"]:
        if f.get("id") == folder_id:
            f["active"] = bool(active)
            _save_store(store)
            return f
    return None


def delete_folder(folder_id: str) -> bool:
    store = _load_store()
    before = len(store["folders"])
    store["folders"] = [f for f in store["folders"] if f.get("id") != folder_id]
    store["chunks"] = [c for c in store["chunks"] if c.get("folder_id") != folder_id]
    if len(store["folders"]) == before:
        return False
    _save_store(store)
    return True


def search_indexed_folders(query: str, folder_id: str = "", top_k: int = 5) -> list[dict[str, Any]]:
    store = _load_store()
    active_ids = {f["id"] for f in store["folders"] if f.get("active", True)}
    if folder_id:
        active_ids = {folder_id}
    if not active_ids:
        return []

    q_terms = _tokenize(query)
    if not q_terms:
        return []
    q_set = set(q_terms)

    candidates = [c for c in store["chunks"] if c.get("folder_id") in active_ids]
    if not candidates:
        return []

    # Fast BM25-lite scoring
    df: dict[str, int] = {t: 0 for t in q_set}
    doc_toks: list[list[str]] = []
    for c in candidates:
        toks = _tokenize(f"{c.get('file', '')} {c.get('text', '')}")
        doc_toks.append(toks)
        s = set(toks)
        for t in q_set:
            if t in s:
                df[t] += 1

    n_docs = len(candidates)
    scored: list[tuple[float, dict[str, Any]]] = []
    for c, toks in zip(candidates, doc_toks):
        if not toks:
            continue
        score = 0.0
        dl = len(toks)
        for t in q_set:
            tf = toks.count(t)
            if tf == 0:
                continue
            idf = math.log(1.0 + (n_docs - df[t] + 0.5) / (df[t] + 0.5))
            score += idf * ((tf * 2.2) / (tf + 1.2 * (0.25 + 0.75 * dl / 120.0)))
        if score > 0.0:
            scored.append((score, c))

    scored.sort(key=lambda x: x[0], reverse=True)
    folder_names = {f["id"]: f["name"] for f in store["folders"]}
    results = []
    for sc, c in scored[:top_k]:
        results.append({
            "folder": folder_names.get(c["folder_id"], ""),
            "file": c["file"],
            "score": round(sc, 2),
            "excerpt": c["text"][:850],
        })
    return results


def build_folder_context_block(prompt: str, max_chars: int = 2400) -> str:
    hits = search_indexed_folders(prompt, top_k=4)
    if not hits or hits[0]["score"] < 1.1:
        return ""
    lines = ["[Indexed Local Folder Excerpts — cite file paths when answering:]"]
    used = len(lines[0])
    for h in hits:
        entry = f"- ({h['folder']}/{h['file']}): {h['excerpt']}"
        if used + len(entry) + 1 > max_chars:
            break
        lines.append(entry)
        used += len(entry) + 1
    return "\n".join(lines) if len(lines) > 1 else ""


def execute_folder_tool(name: str, args: dict[str, Any]) -> str:
    if name != "folder_search":
        return f"Unknown folder tool: {name}"
    q = str(args.get("query", "")).strip()
    fid = str(args.get("folder_id", "")).strip()
    hits = search_indexed_folders(q, folder_id=fid, top_k=6)
    if not hits:
        return f"No indexed local folder excerpts matched '{q}'. Index a folder first via the Folders button."
    out = [f"Found {len(hits)} matching local file excerpt(s):"]
    for h in hits:
        out.append(f"\n--- {h['folder']}/{h['file']} (score {h['score']}) ---\n{h['excerpt']}")
    return "\n".join(out)
