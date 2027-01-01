"""Unified Automatic Crash/Failure/Miscommunication Logger & Instant Bug Reporter.

Zero external dependencies (100% Python 3 Standard Library).
Shared byte-for-byte across Gemma Studio, Gemma Bench, GemmaTurbo OS Node Agent,
Thor Bottom Deck, and Overlay.

Features:
  - Automatic capture of uncaught exceptions (`sys.excepthook`, `threading.excepthook`),
    HTTP 4xx/5xx failures, timeouts, mesh/Ollama/pairing miscommunications, and frontend JS errors.
  - Automatic secret redaction (Gemini API keys, bearer tokens, PINs, passwords) before disk write/export.
  - Bounded rotating JSONL storage (`auto_events.jsonl` + `bug_reports.jsonl`) safe for SD cards.
  - Instant Bug Report recording + one-click Gemini-Ready Plain-Text (.txt) and JSON (.json) export.
"""
from __future__ import annotations

import datetime
import json
import os
import platform
import re
import socket
import subprocess
import sys
import threading
import time
import traceback
import uuid
from pathlib import Path
from typing import Any

_LOCK = threading.Lock()
_HOOKS_INSTALLED = False
_APP_NAME = "gemma-suite"
_APP_VERSION = "12.3.4"
_MAX_LOG_BYTES = 2 * 1024 * 1024  # 2 MB cap per rotating file (SD-card friendly)

_SECRET_PATTERNS = [
    (re.compile(r"AIza[0-9A-Za-z_\-]{20,}"), "[REDACTED_GEMINI_KEY]"),
    (re.compile(r"sk-ant-[0-9A-Za-z_\-]{16,}"), "[REDACTED_ANTHROPIC_KEY]"),
    (re.compile(r"sk-[0-9A-Za-z_\-]{16,}"), "[REDACTED_API_KEY]"),
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]{12,}"), r"\1[REDACTED_TOKEN]"),
    (re.compile(r"(?i)((?:api[_-]?key|token|secret|password|passwd|pin|authorization)\s*[:=]\s*[\x22\x27]?)[^\s&\x22\x27},;]+"), r"\1[REDACTED]"),
]


def redact_secrets(value: Any) -> Any:
    """Recursively redact API keys, tokens, PINs, and passwords from strings/dicts/lists."""
    if isinstance(value, str):
        out = value
        for pat, repl in _SECRET_PATTERNS:
            out = pat.sub(repl, out)
        return out
    if isinstance(value, dict):
        out_d: dict[str, Any] = {}
        for k, v in value.items():
            kl = str(k).lower()
            if any(s in kl for s in ("api_key", "apikey", "password", "passwd", "secret", "authorization", "pairing_token", "auth_token")):
                out_d[k] = "[REDACTED]" if v else ""
            else:
                out_d[k] = redact_secrets(v)
        return out_d
    if isinstance(value, list):
        return [redact_secrets(x) for x in value]
    return value


def get_log_dir() -> Path:
    """Resolve persistent log directory safely inside GEMMA_DATA_DIR or $HOME."""
    env_dir = os.environ.get("GEMMA_LOG_DIR", "").strip()
    if env_dir:
        p = Path(env_dir).expanduser()
    else:
        data_dir = os.environ.get("GEMMA_DATA_DIR", "").strip()
        if data_dir:
            p = Path(data_dir).expanduser() / "logs"
        else:
            p = Path.home() / ".local" / "share" / "gemma-suite" / "logs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _events_file() -> Path:
    return get_log_dir() / "auto_events.jsonl"


def _reports_file() -> Path:
    return get_log_dir() / "bug_reports.jsonl"


def _rotate_if_needed(path: Path) -> None:
    try:
        if path.is_file() and path.stat().st_size > _MAX_LOG_BYTES:
            bak = path.with_suffix(path.suffix + ".1")
            if bak.exists():
                bak.unlink()
            path.rename(bak)
    except Exception:
        pass


def _append_jsonl(path: Path, record: dict[str, Any]) -> None:
    line = json.dumps(redact_secrets(record), ensure_ascii=False) + "\n"
    with _LOCK:
        _rotate_if_needed(path)
        with path.open("a", encoding="utf-8") as f:
            f.write(line)


def _read_jsonl(path: Path, limit: int = 100) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    try:
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except Exception:
        return []
    items: list[dict[str, Any]] = []
    for ln in lines[-max(1, min(limit, 500)):]:
        ln = ln.strip()
        if not ln:
            continue
        try:
            items.append(json.loads(ln))
        except Exception:
            continue
    return items


def _now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log_event(
    level: str,
    category: str,
    message: str,
    *,
    component: str | None = None,
    detail: Any = None,
    tb: str = "",
) -> dict[str, Any]:
    """Record an automatic failure, crash, warning, or miscommunication event."""
    rec: dict[str, Any] = {
        "id": f"evt_{uuid.uuid4().hex[:10]}",
        "ts": _now_iso(),
        "epoch": round(time.time(), 3),
        "level": str(level or "error").lower(),
        "category": str(category or "runtime"),
        "component": str(component or _APP_NAME),
        "version": _APP_VERSION,
        "message": redact_secrets(str(message or ""))[:2000],
    }
    if detail is not None:
        rec["detail"] = redact_secrets(detail)
    if tb:
        rec["traceback"] = redact_secrets(str(tb))[-6000:]
    try:
        _append_jsonl(_events_file(), rec)
    except Exception:
        pass
    return rec


def log_exception(exc: BaseException, *, category: str = "crash", component: str | None = None, detail: Any = None) -> dict[str, Any]:
    tb_txt = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    return log_event("crash", category, f"{type(exc).__name__}: {exc}", component=component, detail=detail, tb=tb_txt)


def log_comm_error(peer: str, message: str, *, status_code: int | None = None, component: str | None = None, detail: Any = None) -> dict[str, Any]:
    d = dict(detail) if isinstance(detail, dict) else ({"raw": detail} if detail is not None else {})
    d["peer"] = peer
    if status_code is not None:
        d["status_code"] = status_code
    return log_event("error", "miscommunication", message, component=component, detail=d)


def log_http_failure(method: str, path: str, status_code: int, *, latency_ms: float = 0.0, client: str = "", detail: Any = None, tb: str = "") -> dict[str, Any]:
    lvl = "crash" if status_code >= 500 else "warn"
    cat = "http_5xx" if status_code >= 500 else "http_4xx"
    return log_event(
        lvl,
        cat,
        f"{method} {path} -> HTTP {status_code} ({round(latency_ms, 1)} ms)",
        detail={"method": method, "path": path, "status_code": status_code, "latency_ms": round(latency_ms, 1), "client": client, "extra": detail},
        tb=tb,
    )


def install_global_hooks(app_name: str, app_version: str) -> None:
    """Install process-wide uncaught exception hooks for main and worker threads."""
    global _HOOKS_INSTALLED, _APP_NAME, _APP_VERSION
    _APP_NAME = app_name
    _APP_VERSION = app_version
    if _HOOKS_INSTALLED:
        return
    _HOOKS_INSTALLED = True

    orig_excepthook = sys.excepthook

    def _sys_hook(exc_type: type[BaseException], exc_val: BaseException, exc_tb: Any) -> None:
        if not issubclass(exc_type, KeyboardInterrupt):
            tb_txt = "".join(traceback.format_exception(exc_type, exc_val, exc_tb))
            log_event("crash", "uncaught_exception", f"{exc_type.__name__}: {exc_val}", component=_APP_NAME, tb=tb_txt)
        orig_excepthook(exc_type, exc_val, exc_tb)

    sys.excepthook = _sys_hook

    if hasattr(threading, "excepthook"):
        orig_th_hook = threading.excepthook

        def _th_hook(args: Any) -> None:
            try:
                tb_txt = "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))
                log_event(
                    "crash",
                    "thread_exception",
                    f"Thread {getattr(args.thread, 'name', '?')}: {args.exc_type.__name__}: {args.exc_value}",
                    component=_APP_NAME,
                    tb=tb_txt,
                )
            except Exception:
                pass
            orig_th_hook(args)

        threading.excepthook = _th_hook


def record_bug_report(
    *,
    title: str = "",
    description: str = "",
    expected: str = "",
    category: str = "general",
    severity: str = "error",
    component: str | None = None,
    device: str = "",
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Save an instant user bug report linked with a snapshot of recent automatic errors."""
    desc = str(description or "").strip()
    ttl = str(title or "").strip() or (desc[:80] if desc else "User Bug Report")
    recent_errs = [e for e in _read_jsonl(_events_file(), limit=30) if e.get("level") in ("crash", "error")][-10:]
    rep: dict[str, Any] = {
        "report_id": f"bug_{datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}",
        "ts": _now_iso(),
        "component": str(component or _APP_NAME),
        "version": _APP_VERSION,
        "category": str(category or "general"),
        "severity": str(severity or "error"),
        "title": redact_secrets(ttl)[:200],
        "description": redact_secrets(desc)[:6000],
        "expected": redact_secrets(str(expected or "").strip())[:2000],
        "device": redact_secrets(str(device or f"{platform.system()} {platform.release()} ({platform.machine()})"))[:200],
        "recent_auto_errors_count": len(recent_errs),
        "recent_auto_error_ids": [e.get("id") for e in recent_errs],
    }
    if extra:
        rep["extra"] = redact_secrets(extra)
    _append_jsonl(_reports_file(), rep)
    log_event("info", "bug_report", f"Recorded bug report {rep['report_id']}: {rep['title']}", component=rep["component"])
    return {"ok": True, "report": rep}


def get_debug_status() -> dict[str, Any]:
    events = _read_jsonl(_events_file(), limit=300)
    reports = _read_jsonl(_reports_file(), limit=100)
    crashes = sum(1 for e in events if e.get("level") == "crash")
    errors = sum(1 for e in events if e.get("level") == "error")
    comms = sum(1 for e in events if e.get("category") == "miscommunication")
    return {
        "ok": True,
        "component": _APP_NAME,
        "version": _APP_VERSION,
        "log_dir": str(get_log_dir()),
        "total_events": len(events),
        "crashes": crashes,
        "errors": errors,
        "miscommunications": comms,
        "bug_reports": len(reports),
        "latest_event_ts": events[-1]["ts"] if events else None,
        "latest_report_ts": reports[-1]["ts"] if reports else None,
    }


def list_logs(limit: int = 100, level: str = "all") -> dict[str, Any]:
    events = _read_jsonl(_events_file(), limit=max(limit, 50))
    if level and level != "all":
        events = [e for e in events if str(e.get("level", "")).lower() == level.lower()]
    reports = _read_jsonl(_reports_file(), limit=50)
    return {
        "ok": True,
        "status": get_debug_status(),
        "events": list(reversed(events[-limit:])),
        "bug_reports": list(reversed(reports)),
    }


def clear_logs() -> dict[str, Any]:
    with _LOCK:
        for p in (_events_file(), _reports_file()):
            if p.is_file():
                p.unlink()
    return {"ok": True, "cleared": True}


def _collect_system_snapshot() -> dict[str, Any]:
    snap: dict[str, Any] = {
        "hostname": socket.gethostname(),
        "os": platform.platform(),
        "system": platform.system(),
        "machine": platform.machine(),
        "python": sys.version.split()[0],
        "component": _APP_NAME,
        "version": _APP_VERSION,
        "generated_at": _now_iso(),
    }
    # Check local install log if present (GemmaTurbo OS one-click installer)
    inst_log = get_log_dir() / "install-gemmaturbo-os.log"
    if inst_log.is_file():
        snap["install_log_tail"] = redact_secrets(inst_log.read_text(encoding="utf-8", errors="ignore")[-4000:])
    # Optional quick doctor check without blocking
    for cmd_name, cmd in (
        ("ollama_version", ["ollama", "--version"]),
        ("tailscale_ip", ["tailscale", "ip", "-4"]),
    ):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=2)
            if r.returncode == 0 and r.stdout.strip():
                snap[cmd_name] = r.stdout.strip().splitlines()[0]
        except Exception:
            pass
    return snap


def build_export_bundle(limit: int = 150) -> dict[str, Any]:
    """Build complete redacted diagnostic bundle (JSON dict)."""
    events = _read_jsonl(_events_file(), limit=limit)
    reports = _read_jsonl(_reports_file(), limit=50)
    return redact_secrets({
        "schema": "gemma-suite-debug-bundle/v1",
        "system": _collect_system_snapshot(),
        "summary": get_debug_status(),
        "bug_reports": reports,
        "auto_events": events,
    })


def format_export_text(limit: int = 150) -> str:
    """Format a clean, Gemini-ready plain-text diagnostic report for instant troubleshooting."""
    b = build_export_bundle(limit=limit)
    sys_i = b["system"]
    summ = b["summary"]
    out: list[str] = [
        "========================================================================",
        "  GEMMA SUITE DIAGNOSTIC & BUG REPORT (GEMINI TROUBLESHOOTING BUNDLE)",
        "========================================================================",
        f"Generated At : {sys_i.get('generated_at')}",
        f"Component    : {sys_i.get('component')} v{sys_i.get('version')}",
        f"Host / OS    : {sys_i.get('hostname')} | {sys_i.get('os')} ({sys_i.get('machine')})",
        f"Python       : {sys_i.get('python')}",
        f"Ollama       : {sys_i.get('ollama_version', 'not detected')}",
        f"Tailscale IP : {sys_i.get('tailscale_ip', 'not detected')}",
        f"Counts       : {summ.get('bug_reports', 0)} bug reports | {summ.get('crashes', 0)} crashes | "
        f"{summ.get('errors', 0)} errors | {summ.get('miscommunications', 0)} miscommunications | "
        f"{summ.get('total_events', 0)} total events",
        "Privacy Note : API keys, tokens, PINs, and passwords have been auto-redacted.",
        "",
        "--- RECORDED BUG REPORTS -----------------------------------------------",
    ]
    if not b["bug_reports"]:
        out.append("(No manual bug reports recorded yet.)")
    else:
        for r in reversed(b["bug_reports"]):
            out.append(f"[{r.get('ts')}] {r.get('report_id')} | {r.get('severity','').upper()} | {r.get('category')} | {r.get('component')} v{r.get('version')}")
            out.append(f"  Title      : {r.get('title')}")
            out.append(f"  What Failed: {r.get('description')}")
            if r.get("expected"):
                out.append(f"  Expected   : {r.get('expected')}")
            out.append(f"  Device     : {r.get('device')}")
            out.append("")

    out.append("--- AUTO-CAPTURED CRASHES, ERRORS & MISCOMMUNICATIONS ------------------")
    if not b["auto_events"]:
        out.append("(No automatic failures or crashes captured yet.)")
    else:
        for e in reversed(b["auto_events"]):
            out.append(f"[{e.get('ts')}] {str(e.get('level','')).upper():5s} | {e.get('category')} | {e.get('component')} | {e.get('message')}")
            if e.get("detail"):
                out.append(f"  detail: {json.dumps(e['detail'], ensure_ascii=False)[:800]}")
            if e.get("traceback"):
                out.append("  traceback:")
                for tl in str(e["traceback"]).splitlines()[-15:]:
                    out.append(f"    {tl}")

    if sys_i.get("install_log_tail"):
        out.append("")
        out.append("--- INSTALLER LOG TAIL (install-gemmaturbo-os.log) ---------------------")
        out.append(sys_i["install_log_tail"])

    out.append("")
    out.append("========================================================================")
    return "\n".join(out) + "\n"


def save_export_file(out_path: str | Path | None = None, fmt: str = "txt", limit: int = 150) -> Path:
    """Write diagnostic report to disk (defaults to ~/Downloads or log_dir/exports)."""
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    ext = "json" if fmt == "json" else "txt"
    if out_path:
        dest = Path(out_path).expanduser()
        if dest.is_dir():
            dest = dest / f"gemma-debug-report-{stamp}.{ext}"
    else:
        dl = Path.home() / "Downloads"
        base = dl if dl.is_dir() else (get_log_dir() / "exports")
        base.mkdir(parents=True, exist_ok=True)
        dest = base / f"gemma-debug-report-{stamp}.{ext}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if ext == "json":
        dest.write_text(json.dumps(build_export_bundle(limit=limit), indent=2) + "\n", encoding="utf-8")
    else:
        dest.write_text(format_export_text(limit=limit), encoding="utf-8")
    return dest


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Gemma Suite Unified Debug Logger & Exporter")
    sub = ap.add_subparsers(dest="cmd")

    p_rep = sub.add_parser("report", help="Record an instant bug report")
    p_rep.add_argument("description", help="What went wrong")
    p_rep.add_argument("--title", default="")
    p_rep.add_argument("--category", default="general")
    p_rep.add_argument("--severity", default="error")
    p_rep.add_argument("--component", default="gemmaturbo-os")
    p_rep.add_argument("--expected", default="")

    p_exp = sub.add_parser("export", help="Export Gemini-ready diagnostic log file")
    p_exp.add_argument("--out", default="")
    p_exp.add_argument("--format", choices=["txt", "json"], default="txt")
    p_exp.add_argument("--component", default="gemmaturbo-os")

    sub.add_parser("status", help="Show log counts and paths")

    args = ap.parse_args()
    if args.cmd == "report":
        res = record_bug_report(
            title=args.title,
            description=args.description,
            expected=args.expected,
            category=args.category,
            severity=args.severity,
            component=args.component,
        )
        print(json.dumps(res, indent=2))
    elif args.cmd == "export":
        _APP_NAME = args.component
        p = save_export_file(args.out or None, fmt=args.format)
        print(str(p))
    else:
        print(json.dumps(get_debug_status(), indent=2))
