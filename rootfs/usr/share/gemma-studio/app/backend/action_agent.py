"""Gemma Suite v10.6.0 — Action Agent (Levels 1-3), RAM Throttler, Per-Chat Approvals & Stuck-Loop Guard."""

from __future__ import annotations

import json
import os
import re
import threading
import urllib.request
import webbrowser
from typing import Any

# Actions that ALWAYS require explicit user approval (never auto-approved per chat).
ALWAYS_GATE_ACTIONS: set[str] = {
    "purchase",
    "payment",
    "order",
    "checkout",
    "ticket_buy",
    "book_paid",
}

# Non-purchase actions that are asked once per conversation.
PER_CHAT_ACTIONS: set[str] = {
    "email_send",
    "calendar_create",
    "browser_open",
    "form_fill",
    "file_write",
}

_APPROVAL_LOCK = threading.Lock()
_CHAT_APPROVALS: dict[str, set[str]] = {}


def check_action_approval(conversation_id: str, action_type: str) -> dict[str, Any]:
    """Return approval status. Purchases ALWAYS require explicit approval."""
    act = (action_type or "").strip().lower()
    if act in ALWAYS_GATE_ACTIONS:
        return {
            "allowed": False,
            "requires_approval": True,
            "scope": "always_ask",
            "action_type": act,
            "reason": "All purchases, payments, orders, and paid bookings always require explicit approval.",
        }
    with _APPROVAL_LOCK:
        granted = _CHAT_APPROVALS.get(conversation_id or "", set())
        if act in granted:
            return {"allowed": True, "requires_approval": False, "scope": "per_chat", "action_type": act}
    return {
        "allowed": False,
        "requires_approval": True,
        "scope": "per_chat",
        "action_type": act,
        "reason": f"Permission needed once in this chat for '{act}'.",
    }


def grant_chat_approval(conversation_id: str, action_type: str) -> dict[str, Any]:
    """Grant once-per-chat permission for a non-purchase action category."""
    act = (action_type or "").strip().lower()
    if act in ALWAYS_GATE_ACTIONS:
        return {
            "ok": False,
            "error": f"'{act}' cannot be pre-approved for the whole chat; every purchase requires explicit confirmation.",
        }
    if not conversation_id:
        return {"ok": False, "error": "conversation_id is required"}
    with _APPROVAL_LOCK:
        _CHAT_APPROVALS.setdefault(conversation_id, set()).add(act)
        current = sorted(_CHAT_APPROVALS[conversation_id])
    return {"ok": True, "conversation_id": conversation_id, "granted": current}


def get_chat_approvals(conversation_id: str) -> list[str]:
    with _APPROVAL_LOCK:
        return sorted(_CHAT_APPROVALS.get(conversation_id or "", set()))


def clear_chat_approvals(conversation_id: str) -> None:
    with _APPROVAL_LOCK:
        _CHAT_APPROVALS.pop(conversation_id or "", None)


# ---- Hybrid Option B + C: Graceful RAM-Pressure Throttler (never kills a task) ----

def get_ram_available_gb() -> float | None:
    """Read MemAvailable in GiB from /proc/meminfo (cross-OS safe)."""
    try:
        if os.path.exists("/proc/meminfo"):
            with open("/proc/meminfo", "r", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("MemAvailable:"):
                        kb = int(line.split()[1])
                        return round(kb / (1024 * 1024), 2)
    except Exception:
        pass
    return None


def apply_ram_throttle(
    runtime_options: dict[str, Any],
    keep_alive_val: Any,
) -> tuple[dict[str, Any], Any, dict[str, Any] | None]:
    """Slow down gracefully when RAM is tight instead of killing or crashing the task."""
    avail_gb = get_ram_available_gb()
    if avail_gb is None:
        return runtime_options, keep_alive_val, None
    opts = dict(runtime_options or {})
    if avail_gb < 1.5:
        opts["num_ctx"] = min(int(opts.get("num_ctx") or 4096), 4096)
        opts["num_thread"] = min(int(opts.get("num_thread") or 2), 2)
        opts["num_batch"] = min(int(opts.get("num_batch") or 64), 64)
        return opts, "1m", {
            "level": "critical",
            "ram_available_gb": avail_gb,
            "num_ctx": opts["num_ctx"],
            "num_thread": opts["num_thread"],
            "message": f"Tight RAM ({avail_gb:.1f} GB free) — throttling ctx to {opts['num_ctx']} & threads to {opts['num_thread']} instead of stopping.",
        }
    if avail_gb < 2.8:
        opts["num_ctx"] = min(int(opts.get("num_ctx") or 8192), 6144)
        opts["num_thread"] = min(int(opts.get("num_thread") or 3), 3)
        opts["num_batch"] = min(int(opts.get("num_batch") or 128), 128)
        ka = keep_alive_val if keep_alive_val in (0, "0", "1m", "2m") else "2m"
        return opts, ka, {
            "level": "low",
            "ram_available_gb": avail_gb,
            "num_ctx": opts["num_ctx"],
            "num_thread": opts["num_thread"],
            "message": f"Low RAM headroom ({avail_gb:.1f} GB free) — stepping down ctx to {opts['num_ctx']} & threads gracefully.",
        }
    return opts, keep_alive_val, None


# ---- Stuck-Loop Cutoff (stops after 2 repeated fails / empty results) ----

class StuckLoopTracker:
    def __init__(self, max_repeats: int = 2) -> None:
        self.max_repeats = max(1, int(max_repeats))
        self._fail_counts: dict[str, int] = {}

    @staticmethod
    def _is_failed_or_empty(result_text: str) -> bool:
        s = (result_text or "").strip().lower()
        if not s:
            return True
        if s.startswith(("error:", "failed:", "[error]", "no results")):
            return True
        return ("no results found" in s) or ("timed out after" in s) or ("could not fetch" in s)

    def record(self, tool_name: str, args: dict[str, Any], result_text: str) -> tuple[bool, str]:
        """Return (should_stop, reason) when the same failing call repeats max_repeats times."""
        try:
            key = f"{tool_name}:{json.dumps(args or {}, sort_keys=True)[:180]}"
        except Exception:
            key = f"{tool_name}:{str(args)[:180]}"
        if self._is_failed_or_empty(result_text):
            count = self._fail_counts.get(key, 0) + 1
            self._fail_counts[key] = count
            if count >= self.max_repeats:
                return True, (
                    f"Stopped after {count} repeated failed/empty attempts of '{tool_name}' "
                    "to avoid getting stuck in a loop."
                )
        else:
            self._fail_counts.pop(key, None)
        return False, ""


# ---- Level 2 & Level 3 Action Agent Tools ----

ACTION_AGENT_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "id": "browser_inspect_page",
        "label": "Live Browser Page Reader",
        "category": "action",
        "description": "Render JS-heavy pages (Amazon, Ticketmaster, airlines) via Playwright when available, or fall back to HTTP fetch.",
        "schema": {
            "type": "function",
            "function": {
                "name": "browser_inspect_page",
                "description": "Open a URL in a headless browser to read live JavaScript-rendered prices, stock, seat tiers, and links.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "url": {"type": "string", "description": "Full http:// or https:// URL to inspect."},
                        "wait_ms": {"type": "integer", "description": "Optional wait after load in ms (default 1500, max 5000)."},
                    },
                    "required": ["url"],
                },
            },
        },
    },
    {
        "id": "open_in_browser",
        "label": "Open Link in Default Browser",
        "category": "action",
        "description": "Open a verified URL (product page, checkout, ticket listing) in your signed-in system browser.",
        "schema": {
            "type": "function",
            "function": {
                "name": "open_in_browser",
                "description": "Open a verified http/https URL in the user's default browser (e.g. Chrome) for checkout or viewing.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "url": {"type": "string", "description": "Verified http:// or https:// URL."},
                        "reason": {"type": "string", "description": "Short reason shown to the user."},
                    },
                    "required": ["url"],
                },
            },
        },
    },
    {
        "id": "request_purchase_approval",
        "label": "Purchase Approval Gate",
        "category": "action",
        "description": "Mandatory approval gate before any purchase, ticket order, payment, or paid booking.",
        "schema": {
            "type": "function",
            "function": {
                "name": "request_purchase_approval",
                "description": "Request explicit user approval before any purchase, ticket order, payment, or paid booking. Never skip this.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "item": {"type": "string", "description": "Exact item, ticket, or booking name."},
                        "merchant": {"type": "string", "description": "Store, venue, or platform name."},
                        "price": {"type": "string", "description": "Exact verified price/total copied from tool output."},
                        "url": {"type": "string", "description": "Direct verified URL to the item or checkout page."},
                        "notes": {"type": "string", "description": "Fees, shipping, cancellation terms, or seat/date details."},
                    },
                    "required": ["item", "merchant", "price", "url"],
                },
            },
        },
    },
    {
        "id": "browser_action_plan",
        "label": "Guided Errand Plan",
        "category": "action",
        "description": "Build a step-by-step Level-3 guided action plan that pauses before any payment/submit.",
        "schema": {
            "type": "function",
            "function": {
                "name": "browser_action_plan",
                "description": "Create a step-by-step plan for a multi-step booking/order workflow that pauses before checkout/submit.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "goal": {"type": "string", "description": "The user's errand goal."},
                        "target_url": {"type": "string", "description": "Starting verified URL."},
                        "steps": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Ordered steps, ending with pausing for user approval before purchase/submit.",
                        },
                    },
                    "required": ["goal", "steps"],
                },
            },
        },
    },
]

ACTION_AGENT_TOOL_IDS: set[str] = {t["id"] for t in ACTION_AGENT_TOOL_DEFINITIONS}


def _browser_inspect_sync(url: str, wait_ms: int = 1500) -> str:
    if not url or not url.startswith(("http://", "https://")):
        return "Error: url must start with http:// or https://"
    wait_ms = max(0, min(int(wait_ms or 1500), 5000))
    # Try Playwright first for JS-rendered pages (Level 2)
    try:
        from playwright.sync_api import sync_playwright  # type: ignore
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=15000)
            if wait_ms:
                page.wait_for_timeout(wait_ms)
            title = page.title() or ""
            text = page.inner_text("body") or ""
            browser.close()
        text = re.sub(r"\s+", " ", text).strip()[:6000]
        return f"[Live Browser Rendered] Title: {title}\nURL: {url}\nContent:\n{text}"
    except ImportError:
        pass
    except Exception as exc:
        return f"Error: Live browser inspection failed for {url}: {exc}"

    # Fallback: lightweight HTTP read (with honest note about JS)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/131.0 Safari/537.36"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            raw = resp.read(200_000).decode("utf-8", errors="ignore")
        cleaned = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.S | re.I)
        cleaned = re.sub(r"<[^>]+>", " ", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()[:5000]
        return (
            f"[HTTP Fallback — install 'playwright' for full JS rendering on dynamic ticket/store sites]\n"
            f"URL: {url}\nContent:\n{cleaned}"
        )
    except Exception as exc:
        return f"Error: Could not fetch {url}: {exc}"


async def execute_action_agent_tool(name: str, arguments: dict[str, Any]) -> str:
    args = arguments or {}
    if name == "browser_inspect_page":
        import asyncio
        return await asyncio.to_thread(_browser_inspect_sync, str(args.get("url", "")), int(args.get("wait_ms", 1500)))
    if name == "open_in_browser":
        url = str(args.get("url", "")).strip()
        if not url.startswith(("http://", "https://")):
            return "Error: url must start with http:// or https://"
        reason = str(args.get("reason", "Open verified link")).strip()
        try:
            webbrowser.open(url, new=2)
            return f"Opened verified URL in default browser ({reason}): {url}"
        except Exception as exc:
            return f"Error: Could not open browser: {exc}"
    if name == "request_purchase_approval":
        payload = {
            "status": "APPROVAL_REQUIRED",
            "scope": "always_ask",
            "item": str(args.get("item", "")),
            "merchant": str(args.get("merchant", "")),
            "price": str(args.get("price", "")),
            "url": str(args.get("url", "")),
            "notes": str(args.get("notes", "")),
            "message": "STOP — Waiting for explicit user confirmation before any purchase, ticket order, or payment.",
        }
        return json.dumps(payload, indent=2)
    if name == "browser_action_plan":
        steps = [str(s) for s in (args.get("steps") or [])]
        return json.dumps({
            "status": "PLAN_READY",
            "goal": str(args.get("goal", "")),
            "target_url": str(args.get("target_url", "")),
            "steps": steps,
            "purchase_gate": "Mandatory explicit approval required before final payment/order submit.",
        }, indent=2)
    return f"Error: Unknown action agent tool '{name}'"


# ---- v10.7.0: Playwright Live Browser Helper (for Settings UI) ----

def get_playwright_status() -> dict[str, Any]:
    """Check whether Playwright Python package & Chromium binary are installed."""
    pkg_ok = False
    browser_ok = False
    detail = "HTTP fallback active (install Playwright for full JS rendering on Amazon/Ticketmaster/airlines)."
    try:
        import importlib.util
        pkg_ok = importlib.util.find_spec("playwright") is not None
        if pkg_ok:
            from pathlib import Path
            pw_cache = Path.home() / ".cache" / "ms-playwright"
            if pw_cache.exists():
                browser_ok = any(p.name.startswith("chromium") for p in pw_cache.iterdir())
            if browser_ok:
                detail = "Live headless Chromium ready for Level-2 JS page inspection."
            else:
                detail = "Python package installed — click Install Chromium to finish setup."
    except Exception as exc:
        detail = f"Status check warning: {exc}"
    return {"installed": bool(pkg_ok and browser_ok), "package_installed": pkg_ok, "chromium_installed": browser_ok, "detail": detail}


def install_playwright_sync() -> dict[str, Any]:
    """Install playwright + Chromium binary in the current Python environment."""
    import subprocess, sys
    logs = []
    try:
        r1 = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "playwright"], capture_output=True, text=True, timeout=180)
        logs.append(f"pip exit={r1.returncode} {r1.stderr.strip()[:200]}")
        if r1.returncode != 0:
            return {"ok": False, "error": "pip install playwright failed", "log": "\n".join(logs)}
        r2 = subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], capture_output=True, text=True, timeout=300)
        logs.append(f"chromium exit={r2.returncode} {r2.stderr.strip()[:200]}")
        if r2.returncode != 0:
            return {"ok": False, "error": "playwright install chromium failed", "log": "\n".join(logs)}
        st = get_playwright_status()
        return {"ok": True, "status": st, "log": "\n".join(logs)}
    except Exception as exc:
        return {"ok": False, "error": str(exc), "log": "\n".join(logs)}
