"""Unified tool registry: Local utilities, Google Web Search, Google Workspace, and 3D CAD."""

from __future__ import annotations

import ast
import asyncio
import html
import math
import operator
import os
import platform
import re
import shutil
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import httpx

from .integrations_apps import DESKTOP_TOOL_DEFINITIONS, DESKTOP_TOOL_IDS, execute_desktop_tool
from .integrations_cad import CAD_TOOL_DEFINITIONS, CAD_TOOL_IDS, execute_cad_tool
from .gemini_cloud import CROSS_MODEL_TOOL_DEFINITIONS, CROSS_MODEL_TOOL_IDS, execute_cross_model_tool
from .integrations_gemini import GEMINI_LINK_TOOL_DEFINITIONS, GEMINI_LINK_TOOL_IDS, execute_gemini_link_tool
from .memory_store import MEMORY_TOOL_DEFINITIONS, MEMORY_TOOL_IDS, execute_memory_tool
from .folder_rag import FOLDER_TOOL_DEFINITIONS, FOLDER_TOOL_IDS, execute_folder_tool
from .integrations_google import GOOGLE_TOOL_DEFINITIONS, GOOGLE_TOOL_IDS, execute_google_tool
from .integrations_mail import MAIL_TOOL_DEFINITIONS, MAIL_TOOL_IDS, execute_mail_tool
from .integrations_gaming import GAMING_TOOL_DEFINITIONS, GAMING_TOOL_IDS, execute_gaming_tool
from .action_agent import ACTION_AGENT_TOOL_DEFINITIONS, ACTION_AGENT_TOOL_IDS, execute_action_agent_tool

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

WEB_TOOL_IDS = {"web_search", "fetch_webpage"}

CORE_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "id": "web_search",
        "label": "Google Web Search",
        "category": "web",
        "description": "Search the live web using Google Search for current facts, docs, and news.",
        "schema": {
            "type": "function",
            "function": {
                "name": "web_search",
                "description": "Search Google for up-to-date information, documentation, prices, or current events.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "The Google search query to run."},
                        "max_results": {"type": "integer", "description": "Maximum number of results to return (1-8, default 5)."},
                    },
                    "required": ["query"],
                },
            },
        },
    },
    {
        "id": "fetch_webpage",
        "label": "Fetch Webpage",
        "category": "web",
        "description": "Download and extract readable text from a URL.",
        "schema": {
            "type": "function",
            "function": {
                "name": "fetch_webpage",
                "description": "Fetch a webpage URL and extract its readable plain-text content.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "url": {"type": "string", "description": "Full http:// or https:// URL to fetch."}
                    },
                    "required": ["url"],
                },
            },
        },
    },
    {
        "id": "calculator",
        "label": "Calculator",
        "category": "local",
        "description": "Evaluate exact arithmetic, algebra, and scientific math expressions.",
        "schema": {
            "type": "function",
            "function": {
                "name": "calculator",
                "description": "Safely evaluate a mathematical expression (supports +, -, *, /, **, %, sqrt, sin, cos, tan, log, log10, exp, abs, round, pi, e).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "expression": {"type": "string", "description": "Math expression, e.g. 'sqrt(144) + 2**8'."}
                    },
                    "required": ["expression"],
                },
            },
        },
    },
    {
        "id": "get_current_time",
        "label": "Local Date & Time",
        "category": "local",
        "description": "Return the current local date, time, day of week, and timezone.",
        "schema": {
            "type": "function",
            "function": {
                "name": "get_current_time",
                "description": "Get the user's current local date, time, weekday, and timezone.",
                "parameters": {"type": "object", "properties": {}},
            },
        },
    },
    {
        "id": "system_info",
        "label": "Fedora System Info",
        "category": "local",
        "description": "Check CPU load, RAM usage, disk space, and uptime on this Fedora machine.",
        "schema": {
            "type": "function",
            "function": {
                "name": "system_info",
                "description": "Read local Linux system telemetry: OS, CPU cores/load, RAM available/used, disk free space, and uptime.",
                "parameters": {"type": "object", "properties": {}},
            },
        },
    },
    {
        "id": "read_local_file",
        "label": "Read Local File",
        "category": "local",
        "description": "Read a plain-text or code file inside your Home directory.",
        "schema": {
            "type": "function",
            "function": {
                "name": "read_local_file",
                "description": "Read a text/code file located inside the user's home directory (max 12 KB).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Path relative to ~ or absolute path inside the user's home directory."}
                    },
                    "required": ["path"],
                },
            },
        },
    },
]

TOOL_DEFINITIONS: list[dict[str, Any]] = (
    CORE_TOOL_DEFINITIONS + GOOGLE_TOOL_DEFINITIONS + CAD_TOOL_DEFINITIONS + DESKTOP_TOOL_DEFINITIONS + GEMINI_LINK_TOOL_DEFINITIONS + CROSS_MODEL_TOOL_DEFINITIONS + MAIL_TOOL_DEFINITIONS + MEMORY_TOOL_DEFINITIONS + FOLDER_TOOL_DEFINITIONS
    + GAMING_TOOL_DEFINITIONS + ACTION_AGENT_TOOL_DEFINITIONS
)
ALL_TOOL_IDS = [t["id"] for t in TOOL_DEFINITIONS]
TOOL_MAP = {t["id"]: t for t in TOOL_DEFINITIONS}




# ---- Zero-Preload Semantic Intent Tool Router ----
# Loads ZERO tool schemas on normal chat turns; detects natural user intent without requiring exact app names.

_INTENT_RULES: dict[str, tuple[str, ...]] = {
    "web": (
        "search", "look up", "latest", "current", "today", "news", "price", "cost", "release",
        "weather", "http://", "https://", "website", "webpage", "url", "who won", "what is the newest",
        "check online", "find online", "compare prices", "specs for", "datasheet",
        "ticket", "tickets", "buy", "order", "book", "booking", "reserve", "reservation",
        "flight", "hotel", "deal", "deals", "stock", "in stock", "availability", "shipping",
        "coupon", "promo", "compare", "best price", "cheapest", "find me", "where can i",
        "concert", "movie", "showtime", "event", "restaurant",
    ),
    "local_math": (
        "calculate", "compute", "sqrt", "ohm", "watt", "voltage", "resistor", "convert ",
        "how many", "percentage", "what time", "what day", "today's date", "current time",
    ),
    "local_sys": (
        "cpu", "ram", "memory", "disk space", "storage", "uptime", "running slow", "headroom",
        "system info", "my computer", "this pc", "this mac", "linux", "read file", "open file",
    ),
    "google": (
        "drive", "doc", "docs", "spreadsheet", "sheet", "sheets", "gmail", "email", "inbox",
        "calendar", "schedule", "meeting", "appointment", "invoice", "receipt", "rate sheet",
        "tracker", "my files", "shared folder", "business hub", "send mail", "upcoming event",
    ),
    "cad": (
        "freecad", "blender", "orcaslicer", "tinkercad", "meshlab", "openscad", "stl", "3mf", "step",
        "3d print", "3d model", "cad", "enclosure", "bracket", "wall mount", "stand", "holder",
        "case for", "snap-fit", "screw hole", "m3", "m4", "mm wall", "tolerance", "clearance",
        "extrude", "fillet", "chamfer", "parametric", "mesh", "slice", "filament", "nozzle",
    ),
    "apps": (
        "open ", "launch ", "start ", "what apps", "installed apps", "software on my", "program",
        "flatpak", "chrome", "cider", "vacuumtube", "flatseal", "rustdesk", "wireshark", "cpu-x",
    ),
    "creative": (
        "gimp", "inkscape", "krita", "kdenlive", "audacity", "darktable", "obs", "ffmpeg", "imagemagick",
        "resize", "crop", "dpi", "600 dpi", "300 dpi", "convert image", "png", "jpg", "webp", "svg",
        "logo", "business card", "vistaprint", "thumbnail", "trim video", "extract audio", "mp4", "mp3",
        "compress video", "edit photo", "edit video", "clip ",
    ),
    "dev": (
        "android", "studio", "gradle", "apk", "adb", "pixel", "thor", "handheld", "caliber", "excaliber",
        "kotlin", "git ", "commit", "branch", "diff", "repo", "workspace", "script", "python", "bash",
        "run this", "execute", "test this code", "write a file", "save file", "my project", "build failed",
        "logcat", "screenshot my phone", "push to phone",
    ),
    "office": (
        "pdf", "okular", "onlyoffice", "libreoffice", "docx", "xlsx", "pptx", "word doc", "powerpoint",
        "extract text from", "read this pdf", "clipboard", "copy to clipboard", "what did i copy", "wl-copy",
    ),
    "sysnet": (
        "tailscale", "syncthing", "kdeconnect", "gsconnect", "ping my phone", "send to my phone",
        "thermal", "temperature", "running hot", "fan speed", "smartctl", "ssd health", "drive health",
        "brightness", "wifi", "ip address", "network", "bench diagnostic", "mesh",
    ),
    "gemini_link": (
        "gemini", "on the go", "phone chat", "imported chat", "vault", "gemini inbox", "continue from",
        "what we talked about", "earlier on my phone",
    ),
    "mail": (
        "email", "emails", "hotmail", "outlook", "yahoo", "icloud", "proton", "zoho", "fastmail",
        "inbox", "outbox", "sent mail", "unsubscribe", "subscription", "subscriptions", "newsletter",
        "newsletters", "spam", "junk mail", "clean up my email", "clean my inbox", "clean inbox",
        "check my mail", "send an email", "reply to email", "mailbox", "mail accounts",
    ),
    "folder": (
        "folder", "indexed", "manual", "manuals", "repo", "codebase", "local docs",
        "my notes", "project files", "in my folder", "search folder",
    ),
    "memory": (
        "remember", "don't forget", "dont forget", "keep in mind", "from now on",
        "my preference", "forget that", "forget about", "what do you know about me",
        "my memory", "saved memories", "save to memory", "update memory",
    ),
    "bridge": (
        "ask gemini", "ask gemma", "second opinion", "consult", "other model", "previous chat",
        "remember when", "earlier chat", "shared chat", "check my other chats",
    ),
    "gaming": (
        "steam", "steamgriddb", "retroachievements", "xbox", "gamerscore", "playstation", "psn",
        "nintendo", "eshop", "switch online", "geforce now", "gfn", "gog", "epic games", "heroic",
        "lutris", "achievement", "achievements", "trophy", "trophies", "game deal", "game sale",
        "games on sale", "cheapshark", "isthereanydeal", "box art", "grid art", "hero banner",
        "owned games", "game library", "playtime", "custom api", "api vault",
    ),
}


def select_tools_for_prompt(
    prompt: str,
    enabled_ids: list[str],
    *,
    is_deep_agent: bool = False,
    is_builder: bool = False,
    builder_submode: str = "software",
    web_on: bool = True,
    google_on: bool = True,
    cad_on: bool = True,
    desktop_on: bool = True,
) -> list[str]:
    """Return ONLY the minimal tool IDs needed for this specific prompt (0 tools for normal chat!)."""
    if not enabled_ids:
        return []
    if is_builder:
        sub = (builder_submode or "software").strip().lower()
        b_ids: set[str] = {"calculator", "get_current_time", "read_local_file"}
        if web_on:
            b_ids |= WEB_TOOL_IDS
        if desktop_on:
            from .integrations_apps import (
                APP_LAUNCHER_TOOL_IDS, CREATIVE_TOOL_IDS, DEV_TOOL_IDS, OFFICE_TOOL_IDS, SYSNET_TOOL_IDS
            )
        else:
            APP_LAUNCHER_TOOL_IDS = CREATIVE_TOOL_IDS = DEV_TOOL_IDS = OFFICE_TOOL_IDS = SYSNET_TOOL_IDS = set()
        if sub == "cad_3d":
            if cad_on:
                b_ids |= CAD_TOOL_IDS
            b_ids |= CREATIVE_TOOL_IDS
        elif sub == "engineering":
            if cad_on:
                b_ids |= CAD_TOOL_IDS
            b_ids |= SYSNET_TOOL_IDS | OFFICE_TOOL_IDS | {"system_info"}
        elif sub == "home_mockup":
            if cad_on:
                b_ids |= CAD_TOOL_IDS
            b_ids |= CREATIVE_TOOL_IDS | OFFICE_TOOL_IDS
        else:  # software
            b_ids |= DEV_TOOL_IDS | APP_LAUNCHER_TOOL_IDS | FOLDER_TOOL_IDS
        # Include any new action tools if explicitly needed? No — keep Builder focused on building!
        return [
            tid for tid in enabled_ids
            if tid in b_ids
            and not (tid in WEB_TOOL_IDS and not web_on)
            and not (tid in CAD_TOOL_IDS and not cad_on)
            and not (tid in DESKTOP_TOOL_IDS and not desktop_on)
        ]

    if is_deep_agent:
        # Deep Agent Action Mode: lean errand/research/booking toolbelt by default.
        # Engineering/CAD/dev/desktop-launcher tools stay excluded unless the user explicitly asks for them,
        # keeping small local models fast, focused on real-world tasks, and free of context bloat.
        p_da = (prompt or "").lower()
        da_ids: set[str] = {"calculator", "get_current_time"} | ACTION_AGENT_TOOL_IDS
        if web_on:
            da_ids |= WEB_TOOL_IDS
        if google_on:
            da_ids |= GOOGLE_TOOL_IDS
        da_ids |= MAIL_TOOL_IDS | MEMORY_TOOL_IDS | CROSS_MODEL_TOOL_IDS
        if any(c in p_da for c in _INTENT_RULES.get("gaming", ())):
            da_ids |= GAMING_TOOL_IDS
        if cad_on and any(c in p_da for c in _INTENT_RULES.get("cad", ())):
            da_ids |= CAD_TOOL_IDS
        if desktop_on:
            from .integrations_apps import (
                APP_LAUNCHER_TOOL_IDS, CREATIVE_TOOL_IDS, DEV_TOOL_IDS, OFFICE_TOOL_IDS, SYSNET_TOOL_IDS
            )
            if any(c in p_da for c in _INTENT_RULES.get("dev", ())):
                da_ids |= DEV_TOOL_IDS | {"read_local_file"}
            if any(c in p_da for c in _INTENT_RULES.get("creative", ())):
                da_ids |= CREATIVE_TOOL_IDS
            if any(c in p_da for c in _INTENT_RULES.get("apps", ())):
                da_ids |= APP_LAUNCHER_TOOL_IDS
            if any(c in p_da for c in _INTENT_RULES.get("office", ())):
                da_ids |= OFFICE_TOOL_IDS
            if any(c in p_da for c in _INTENT_RULES.get("sysnet", ())):
                da_ids |= SYSNET_TOOL_IDS | {"system_info"}
        if any(c in p_da for c in _INTENT_RULES.get("folder", ())):
            da_ids |= FOLDER_TOOL_IDS
        if any(c in p_da for c in _INTENT_RULES.get("gemini_link", ())):
            da_ids |= GEMINI_LINK_TOOL_IDS
        return [
            tid for tid in enabled_ids
            if tid in da_ids
            and not (tid in WEB_TOOL_IDS and not web_on)
            and not (tid in GOOGLE_TOOL_IDS and not google_on)
            and not (tid in CAD_TOOL_IDS and not cad_on)
            and not (tid in DESKTOP_TOOL_IDS and not desktop_on)
        ]

    p = (prompt or "").lower()
    matched: set[str] = set()
    for group, cues in _INTENT_RULES.items():
        if any(c in p for c in cues):
            matched.add(group)

    # Zero-preload guarantee: pure conversational/writing/knowledge prompts load 0 tools!
    if not matched:
        return []

    allowed_ids: set[str] = set()
    if "web" in matched and web_on:
        allowed_ids |= WEB_TOOL_IDS
    if "local_math" in matched:
        allowed_ids |= {"calculator", "get_current_time"}
    if "local_sys" in matched:
        allowed_ids |= {"system_info", "read_local_file"}
    if "google" in matched and google_on:
        allowed_ids |= GOOGLE_TOOL_IDS
    if "cad" in matched and cad_on:
        allowed_ids |= CAD_TOOL_IDS
    if desktop_on:
        from .integrations_apps import (
            APP_LAUNCHER_TOOL_IDS, CREATIVE_TOOL_IDS, DEV_TOOL_IDS, OFFICE_TOOL_IDS, SYSNET_TOOL_IDS
        )
        if "apps" in matched:
            allowed_ids |= APP_LAUNCHER_TOOL_IDS
        if "creative" in matched:
            allowed_ids |= CREATIVE_TOOL_IDS
        if "dev" in matched:
            allowed_ids |= DEV_TOOL_IDS | {"read_local_file"}
        if "office" in matched:
            allowed_ids |= OFFICE_TOOL_IDS
        if "sysnet" in matched:
            allowed_ids |= SYSNET_TOOL_IDS | {"system_info"}
    if "gemini_link" in matched:
        allowed_ids |= GEMINI_LINK_TOOL_IDS
    if "bridge" in matched:
        allowed_ids |= CROSS_MODEL_TOOL_IDS
    if "memory" in matched:
        allowed_ids |= MEMORY_TOOL_IDS
    if "folder" in matched:
        allowed_ids |= FOLDER_TOOL_IDS
    if "mail" in matched:
        allowed_ids |= MAIL_TOOL_IDS
    if "gaming" in matched:
        allowed_ids |= GAMING_TOOL_IDS

    return [tid for tid in enabled_ids if tid in allowed_ids]

def get_ollama_tool_schemas(enabled_tool_ids: list[str]) -> list[dict[str, Any]]:
    return [TOOL_MAP[tid]["schema"] for tid in enabled_tool_ids if tid in TOOL_MAP]


# ---- Safe Math Evaluator ----

_SAFE_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

_SAFE_FUNCS = {
    "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan,
    "asin": math.asin, "acos": math.acos, "atan": math.atan, "log": math.log,
    "log10": math.log10, "log2": math.log2, "exp": math.exp, "fabs": math.fabs,
    "abs": abs, "round": round, "floor": math.floor, "ceil": math.ceil,
    "min": min, "max": max, "pow": pow,
}
_SAFE_CONSTS = {"pi": math.pi, "e": math.e, "tau": math.tau}


def _eval_ast(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.Name) and node.id in _SAFE_CONSTS:
        return _SAFE_CONSTS[node.id]
    if isinstance(node, ast.UnaryOp) and type(node.op) in _SAFE_OPS:
        return _SAFE_OPS[type(node.op)](_eval_ast(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _SAFE_OPS:
        left = _eval_ast(node.left)
        right = _eval_ast(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 1000:
            raise ValueError("Exponent too large")
        return _SAFE_OPS[type(node.op)](left, right)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _SAFE_FUNCS:
        return float(_SAFE_FUNCS[node.func.id](*[_eval_ast(a) for a in node.args]))
    raise ValueError(f"Unsupported expression element: {type(node).__name__}")


def _run_calculator(args: dict[str, Any]) -> str:
    expr = str(args.get("expression", "")).strip()
    if not expr:
        return "Error: empty expression"
    try:
        val = _eval_ast(ast.parse(expr, mode="eval").body)
        return str(int(val)) if val.is_integer() else f"{val:.10g}"
    except Exception as exc:
        return f"Calculator error: {exc}"


def _run_current_time() -> str:
    return datetime.now().astimezone().strftime("%A, %B %d, %Y %I:%M:%S %p %Z (UTC%z)")


def _run_system_info() -> str:
    lines = [f"OS: {platform.system()} {platform.release()} ({platform.machine()})"]
    os_release = Path("/etc/os-release")
    if os_release.exists():
        for line in os_release.read_text(errors="ignore").splitlines():
            if line.startswith("PRETTY_NAME="):
                pretty = line.split("=", 1)[1].strip().strip('"')
                lines[0] = f"OS: {pretty} ({platform.release()})"
                break
    lines.append(f"CPU Threads: {os.cpu_count() or 'unknown'}")
    if hasattr(os, "getloadavg"):
        l1, l5, l15 = os.getloadavg()
        lines.append(f"Load Average (1m/5m/15m): {l1:.2f}, {l5:.2f}, {l15:.2f}")
    meminfo = Path("/proc/meminfo")
    if meminfo.exists():
        kv = {}
        for line in meminfo.read_text(errors="ignore").splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[1].isdigit():
                kv[parts[0].rstrip(":")] = int(parts[1])
        total_gb = kv.get("MemTotal", 0) / (1024 * 1024)
        avail_gb = kv.get("MemAvailable", 0) / (1024 * 1024)
        lines.append(f"RAM: {max(0.0, total_gb - avail_gb):.2f} GiB used / {total_gb:.2f} GiB total ({avail_gb:.2f} GiB available)")
    uptime_p = Path("/proc/uptime")
    if uptime_p.exists():
        secs = int(float(uptime_p.read_text().split()[0]))
        hrs, rem = divmod(secs, 3600)
        lines.append(f"Uptime: {hrs}h {rem // 60}m")
    disk = shutil.disk_usage(str(Path.home()))
    lines.append(f"Disk (~): {disk.free / (1024**3):.1f} GiB free / {disk.total / (1024**3):.1f} GiB total")
    return "\n".join(lines)


def _run_read_local_file(args: dict[str, Any]) -> str:
    raw_path = str(args.get("path", "")).strip()
    if not raw_path:
        return "Error: path is required"
    home = Path.home().resolve()
    candidate = Path(raw_path).expanduser()
    if not candidate.is_absolute():
        candidate = home / candidate
    try:
        resolved = candidate.resolve()
    except Exception as exc:
        return f"Invalid path: {exc}"
    if home != resolved and home not in resolved.parents:
        return "Access denied: only files inside your home directory can be read."
    if not resolved.exists() or not resolved.is_file():
        return f"File not found: {resolved}"
    try:
        data = resolved.read_bytes()[:12288]
        text = data.decode("utf-8", errors="replace")
        if resolved.stat().st_size > 12288:
            text += "\n... [truncated at 12 KB]"
        return text
    except Exception as exc:
        return f"Could not read file: {exc}"


# ---- Google Web Search ----

def _clean_html(raw: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw))).strip()


async def _google_cse_search(query: str, max_results: int, api_key: str, cx: str) -> list[str]:
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.get(
            "https://www.googleapis.com/customsearch/v1",
            params={"key": api_key, "cx": cx, "q": query, "num": min(10, max_results)},
        )
        r.raise_for_status()
        items = r.json().get("items") or []
    return [
        f"- {it.get('title', '')}\n  URL: {it.get('link', '')}\n  {it.get('snippet', '')}"
        for it in items[:max_results]
    ]


async def _google_html_search(query: str, max_results: int) -> list[str]:
    async with httpx.AsyncClient(
        timeout=10.0,
        follow_redirects=True,
        headers={"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"},
        cookies={"CONSENT": "PENDING+987"},
    ) as client:
        r = await client.get(
            "https://www.google.com/search",
            params={"q": query, "hl": "en", "gl": "us", "num": max_results + 2, "gbv": "1"},
        )
        r.raise_for_status()
        body = r.text

    results: list[str] = []
    seen_urls: set[str] = set()
    for m in re.finditer(r'href="/url\?q=(https?://[^"&]+)[^"]*"[^>]*>(.*?)</a>', body, flags=re.S):
        url = unquote(m.group(1))
        if any(s in url for s in ("accounts.google.com", "support.google.com", "policies.google.com", "maps.google.com")):
            continue
        if url in seen_urls:
            continue
        title = _clean_html(m.group(2))
        if not title or len(title) < 3:
            continue
        seen_urls.add(url)
        snip = _clean_html(body[m.end() : m.end() + 900])
        if len(snip) > 260:
            snip = snip[:260].rsplit(" ", 1)[0] + "…"
        results.append(f"- {title}\n  URL: {url}\n  {snip}")
        if len(results) >= max_results:
            break
    return results


async def _google_news_rss_search(query: str, max_results: int) -> list[str]:
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True, headers={"User-Agent": USER_AGENT}) as client:
        r = await client.get(
            "https://news.google.com/rss/search",
            params={"q": query, "hl": "en-US", "gl": "US", "ceid": "US:en"},
        )
        r.raise_for_status()
    root = ET.fromstring(r.text)
    return [
        f"- {(it.findtext('title') or '').strip()}\n  URL: {(it.findtext('link') or '').strip()}\n  Published: {(it.findtext('pubDate') or '').strip()}"
        for it in root.findall(".//item")[:max_results]
    ]


async def _run_web_search(args: dict[str, Any]) -> str:
    query = str(args.get("query", "")).strip()
    if not query:
        return "Error: query is required"
    max_results = max(1, min(8, int(args.get("max_results") or 5)))

    cse_key = os.environ.get("GOOGLE_CSE_API_KEY", "").strip()
    cse_cx = os.environ.get("GOOGLE_CSE_CX", "").strip()
    if cse_key and cse_cx:
        try:
            res = await _google_cse_search(query, max_results, cse_key, cse_cx)
            if res:
                return "Google Search results:\n\n" + "\n\n".join(res)
        except Exception:
            pass
    try:
        res = await _google_html_search(query, max_results)
        if res:
            return "Google Search results:\n\n" + "\n\n".join(res)
    except Exception:
        pass
    try:
        res = await _google_news_rss_search(query, max_results)
        if res:
            return "Google News results:\n\n" + "\n\n".join(res)
    except Exception as exc:
        return f"Google search failed: {exc}"
    return f"No Google results found for '{query}'."


async def _run_fetch_webpage(args: dict[str, Any]) -> str:
    url = str(args.get("url", "")).strip()
    if not url.startswith(("http://", "https://")):
        return "Error: URL must start with http:// or https://"
    try:
        async with httpx.AsyncClient(timeout=12.0, follow_redirects=True, headers={"User-Agent": USER_AGENT}) as client:
            r = await client.get(url)
            r.raise_for_status()
            raw = r.text
    except Exception as exc:
        return f"Failed to fetch URL: {exc}"
    cleaned = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", raw, flags=re.S | re.I)
    cleaned = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", cleaned))).strip()
    return (cleaned[:6000] + " ... [truncated]") if len(cleaned) > 6000 else (cleaned or "Page returned no readable text.")


async def execute_tool(name: str, arguments: dict[str, Any]) -> str:
    if name == "web_search":
        return await _run_web_search(arguments)
    if name == "fetch_webpage":
        return await _run_fetch_webpage(arguments)
    if name == "calculator":
        return _run_calculator(arguments)
    if name == "get_current_time":
        return _run_current_time()
    if name == "system_info":
        return _run_system_info()
    if name == "read_local_file":
        return _run_read_local_file(arguments)
    if name in GOOGLE_TOOL_IDS:
        return await asyncio.to_thread(execute_google_tool, name, arguments)
    if name in CAD_TOOL_IDS:
        return await asyncio.to_thread(execute_cad_tool, name, arguments)
    if name in DESKTOP_TOOL_IDS:
        return await asyncio.to_thread(execute_desktop_tool, name, arguments)
    if name in GEMINI_LINK_TOOL_IDS:
        return await asyncio.to_thread(execute_gemini_link_tool, name, arguments)
    if name in MEMORY_TOOL_IDS:
        return await asyncio.to_thread(execute_memory_tool, name, arguments)
    if name in FOLDER_TOOL_IDS:
        return await asyncio.to_thread(execute_folder_tool, name, arguments)
    if name in CROSS_MODEL_TOOL_IDS:
        return await execute_cross_model_tool(name, arguments)
    if name in MAIL_TOOL_IDS:
        return await asyncio.to_thread(execute_mail_tool, name, arguments)
    if name in GAMING_TOOL_IDS:
        return await asyncio.to_thread(execute_gaming_tool, name, arguments)
    return f"Unknown tool: {name}"
