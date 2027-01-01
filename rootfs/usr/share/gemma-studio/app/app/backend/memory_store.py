"""Real Persistent Long-Term Memory for Capable Models (4B+ Local Gemma & Cloud Gemini).

Features:
- SQLite-backed memories (profile, preference, project, hardware, rule, fact) with pinning & deduplication
- Capability gating: only injects memory into capable models (>=3.5B, tool/thinking-capable, or Cloud Gemini)
  so tiny 1B models stay fast and focused
- Compact relevance retrieval: injects pinned + prompt-relevant memories capped at ~400 tokens (zero CPU bloat)
- 3 native model tools: memory_save, memory_recall, memory_forget
- Zero-overhead passive capture for explicit cues ("remember that...", "from now on...", "my preference is...")
"""

from __future__ import annotations

import re
from typing import Any

from . import db, gemini_cloud, hw_optimizer

MEMORY_CATEGORIES = ("profile", "preference", "project", "hardware", "rule", "fact")

MEMORY_TOOL_IDS = {"memory_save", "memory_recall", "memory_forget"}

MEMORY_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "id": "memory_save",
        "label": "Save Long-Term Memory",
        "category": "memory",
        "description": "Save an enduring user fact, preference, hardware detail, project context, or rule across all future chats.",
        "schema": {
            "type": "function",
            "function": {
                "name": "memory_save",
                "description": "Save a concise, enduring fact or preference about the user to persistent long-term memory so future chats remember it.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "content": {
                            "type": "string",
                            "description": "Concise, self-contained fact or preference (e.g. 'User runs Linux on a 16GB RAM workstation').",
                        },
                        "category": {
                            "type": "string",
                            "description": "One of: profile, preference, project, hardware, rule, fact.",
                        },
                        "pinned": {
                            "type": "boolean",
                            "description": "Set true only for core always-on rules or identity facts.",
                        },
                    },
                    "required": ["content"],
                },
            },
        },
    },
    {
        "id": "memory_recall",
        "label": "Search Long-Term Memory",
        "category": "memory",
        "description": "Search or list all saved long-term memories about the user.",
        "schema": {
            "type": "function",
            "function": {
                "name": "memory_recall",
                "description": "Search persistent long-term memories by keyword, or leave query empty to list recent memories.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Optional keywords to search saved memories.",
                        },
                    },
                },
            },
        },
    },
    {
        "id": "memory_forget",
        "label": "Delete Long-Term Memory",
        "category": "memory",
        "description": "Delete an outdated or corrected memory by its ID or matching keywords.",
        "schema": {
            "type": "function",
            "function": {
                "name": "memory_forget",
                "description": "Remove a saved memory from long-term memory by its ID or matching text.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "target": {
                            "type": "string",
                            "description": "Memory ID or exact/partial text of the memory to delete.",
                        },
                    },
                    "required": ["target"],
                },
            },
        },
    },
]

_STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "from", "have", "what", "when",
    "where", "which", "about", "into", "your", "their", "there", "here", "would",
    "could", "should", "just", "like", "make", "want", "need", "help", "please",
    "using", "used", "does", "dont", "cant", "will", "been", "being", "some",
}

_EXPLICIT_SAVE_PATTERNS: list[tuple[re.Pattern[str], str, bool]] = [
    (re.compile(r"(?:please\s+)?remember\s+(?:that\s+)?(.{8,240})", re.I), "fact", False),
    (re.compile(r"don['’]t\s+forget\s+(?:that\s+)?(.{8,240})", re.I), "fact", False),
    (re.compile(r"keep\s+in\s+mind\s+(?:that\s+)?(.{8,240})", re.I), "preference", False),
    (re.compile(r"from\s+now\s+on[,\s]+(?:always\s+)?(.{8,240})", re.I), "rule", True),
    (re.compile(r"save\s+(?:this\s+)?to\s+memory[:\s]+(.{8,240})", re.I), "fact", False),
]


def is_memory_capable(model_name: str, caps: dict[str, Any]) -> tuple[bool, str]:
    """Return (capable, reason) — gates memory to capable models (>=3.5B, tool/thinking, or Cloud Gemini)."""
    if gemini_cloud.is_cloud_gemini(model_name):
        return True, "Cloud Gemini (1M context)"
    if caps.get("embedding_only"):
        return False, "Embedding-only model"
    params_b = hw_optimizer._parse_param_billions(str(caps.get("parameter_size") or ""), model_name)
    if params_b >= 3.5:
        return True, f"{params_b:g}B capable local model"
    if caps.get("tools") and caps.get("thinking"):
        return True, "Tool & thinking capable model"
    return False, f"Compact {params_b:g}B model (memory skipped to keep context fast)"


def _tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]{3,}", (text or "").lower())
    return {w for w in words if w not in _STOPWORDS}


def build_memory_block(prompt: str, max_items: int = 10, max_chars: int = 1600) -> str:
    """Select pinned + prompt-relevant memories within a compact token budget."""
    all_mems = db.list_memories(limit=120)
    if not all_mems:
        return ""

    pinned = [m for m in all_mems if m.get("pinned")]
    unpinned = [m for m in all_mems if not m.get("pinned")]

    q_tokens = _tokenize(prompt)
    scored: list[tuple[float, dict[str, Any]]] = []
    for idx, m in enumerate(unpinned):
        m_tokens = _tokenize(f"{m.get('category', '')} {m.get('content', '')}")
        overlap = len(q_tokens & m_tokens) if q_tokens else 0
        recency_bonus = max(0.0, 0.35 - idx * 0.01)
        score = overlap * 2.0 + recency_bonus
        if overlap > 0 or idx < 4:
            scored.append((score, m))
    scored.sort(key=lambda x: x[0], reverse=True)

    selected: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for m in pinned[:5]:
        selected.append(m)
        seen_ids.add(m["id"])
    for _, m in scored:
        if len(selected) >= max_items:
            break
        if m["id"] not in seen_ids:
            selected.append(m)
            seen_ids.add(m["id"])

    if not selected:
        return ""

    lines = ["[User Long-Term Memory — apply naturally when relevant; never contradict explicit current instructions:]"]
    used_chars = len(lines[0])
    for m in selected:
        tag = f"{m.get('category', 'fact').upper()}"
        pin_mark = " ★" if m.get("pinned") else ""
        line = f"- [{tag}{pin_mark}] {m['content']}"
        if used_chars + len(line) + 1 > max_chars:
            break
        lines.append(line)
        used_chars += len(line) + 1

    return "\n".join(lines) if len(lines) > 1 else ""


def capture_explicit_memory(prompt: str) -> dict[str, Any] | None:
    """Zero-LLM-overhead capture when user explicitly says 'remember that...' or 'from now on...'."""
    text = (prompt or "").strip()
    if not text or len(text) > 800:
        return None
    # Skip questions like "do you remember what I said?"
    if re.search(r"\b(do you remember|can you remember|what do you remember)\b", text, re.I):
        return None
    for pat, default_cat, default_pin in _EXPLICIT_SAVE_PATTERNS:
        m = pat.search(text)
        if not m:
            continue
        fact = m.group(1).strip().rstrip(".")
        # Stop at sentence break if very long
        if ". " in fact and len(fact) > 140:
            fact = fact.split(". ", 1)[0].strip()
        if len(fact) < 8:
            continue
        cat = default_cat
        low = fact.lower()
        if any(k in low for k in ("desktop", "laptop", "fedora", "ubuntu", "windows", "macos", "ram", "gpu", "cpu", "printer", "linux")):
            cat = "hardware"
        elif any(k in low for k in ("prefer", "like", "style", "tone", "always", "never", "format")):
            cat = "preference"
        elif any(k in low for k in ("project", "workshop", "app", "building", "business")):
            cat = "project"
        return db.add_memory(content=fact, category=cat, pinned=default_pin, source="auto")
    return None


def execute_memory_tool(name: str, args: dict[str, Any]) -> str:
    if name == "memory_save":
        content = str(args.get("content", "")).strip()
        if not content:
            return "Memory content cannot be empty."
        cat = str(args.get("category", "fact")).strip().lower()
        if cat not in MEMORY_CATEGORIES:
            cat = "fact"
        pinned = bool(args.get("pinned", False))
        item = db.add_memory(content=content, category=cat, pinned=pinned, source="model")
        return f"Saved to Long-Term Memory [{item['category']}] (id={item['id']}): {item['content']}"

    if name == "memory_recall":
        q = str(args.get("query", "")).strip()
        items = db.list_memories(search=q, limit=25)
        if not items:
            return f"No saved memories matched '{q}'." if q else "No long-term memories saved yet."
        lines = [f"Found {len(items)} saved memories:"]
        for m in items:
            star = " ★" if m.get("pinned") else ""
            lines.append(f"- ({m['id']}) [{m['category']}{star}] {m['content']}")
        return "\n".join(lines)

    if name == "memory_forget":
        target = str(args.get("target", "")).strip()
        if not target:
            return "Provide a memory ID or matching text to forget."
        if db.delete_memory(target):
            return f"Deleted memory {target}."
        matches = db.list_memories(search=target, limit=5)
        if not matches:
            return f"No memory matched '{target}'."
        removed = []
        for m in matches[:2]:
            if db.delete_memory(m["id"]):
                removed.append(m["content"])
        return f"Deleted {len(removed)} matching memory item(s): " + "; ".join(removed)

    return f"Unknown memory tool: {name}"
