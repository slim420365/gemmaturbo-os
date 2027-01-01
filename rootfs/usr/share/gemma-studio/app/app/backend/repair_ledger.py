"""Gemma Suite v12.3.4 / Gemma Bench v5.1.1 — Before/After Repair Ledger & Diff PDF Export."""
from __future__ import annotations

import html
import json
import time
from pathlib import Path
from typing import Any

LEDGER_PATH = Path.home() / ".config/gemma-suite/repair-ledger.json"


def _load_ledger(path: Path | None = None) -> dict[str, Any]:
    p = path or LEDGER_PATH
    if p.is_file():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("tickets"), dict):
                return data
        except Exception:
            pass
    return {"schema_version": "1.0", "tickets": {}}


def _save_ledger(data: dict[str, Any], path: Path | None = None) -> None:
    p = path or LEDGER_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def compute_diff(before: dict[str, Any] | None, after: dict[str, Any] | None) -> dict[str, Any]:
    if not before or not after:
        return {"status": "PENDING_AFTER" if before and not after else "PENDING_BEFORE", "deltas": {}}
    deltas: dict[str, Any] = {}
    improvements = 0
    regressions = 0

    for key, lower_is_better in (
        ("cpu_temp_c", True),
        ("gpu_temp_c", True),
        ("ram_errors", True),
        ("boot_time_s", True),
        ("bench_score", False),
        ("battery_health_pct", False),
    ):
        b_val = before.get(key)
        a_val = after.get(key)
        if b_val is not None and a_val is not None:
            try:
                bf = float(b_val)
                af = float(a_val)
                diff = round(af - bf, 2)
                deltas[key] = {"before": bf, "after": af, "delta": diff}
                if diff != 0:
                    if (lower_is_better and diff < 0) or (not lower_is_better and diff > 0):
                        improvements += 1
                    else:
                        regressions += 1
            except (TypeError, ValueError):
                pass

    b_smart = str(before.get("smart_health") or "UNKNOWN").upper()
    a_smart = str(after.get("smart_health") or "UNKNOWN").upper()
    deltas["smart_health"] = {"before": b_smart, "after": a_smart, "changed": b_smart != a_smart}
    if b_smart not in ("OK", "PASSED", "HEALTHY") and a_smart in ("OK", "PASSED", "HEALTHY"):
        improvements += 1

    if regressions > 0 and improvements == 0:
        outcome = "REGRESSED"
    elif improvements > 0 and regressions == 0:
        outcome = "RESOLVED" if int(after.get("ram_errors") or 0) == 0 else "IMPROVED"
    elif improvements > 0:
        outcome = "MIXED_IMPROVED"
    else:
        outcome = "UNCHANGED"

    return {
        "status": outcome,
        "improvements": improvements,
        "regressions": regressions,
        "deltas": deltas,
    }


def record_snapshot(
    ticket_id: str,
    phase: str,
    metrics: dict[str, Any],
    device_name: str = "",
    customer_ref: str = "",
    notes: str = "",
    path: Path | None = None,
) -> dict[str, Any]:
    tid = (ticket_id or "").strip()
    ph = (phase or "").strip().lower()
    if not tid:
        return {"ok": False, "error": "ticket_id is required."}
    if ph not in ("before", "after"):
        return {"ok": False, "error": "phase must be 'before' or 'after'."}

    data = _load_ledger(path)
    now = int(time.time())
    ticket = data["tickets"].get(tid) or {
        "ticket_id": tid,
        "device_name": device_name or tid,
        "customer_ref": customer_ref,
        "notes": notes,
        "created_at": now,
        "updated_at": now,
        "before": None,
        "after": None,
    }
    if device_name:
        ticket["device_name"] = device_name
    if customer_ref:
        ticket["customer_ref"] = customer_ref
    if notes:
        ticket["notes"] = notes

    snap = {
        "cpu_temp_c": metrics.get("cpu_temp_c"),
        "gpu_temp_c": metrics.get("gpu_temp_c"),
        "ram_errors": int(metrics.get("ram_errors") or 0),
        "smart_health": str(metrics.get("smart_health") or "OK"),
        "boot_time_s": metrics.get("boot_time_s"),
        "bench_score": metrics.get("bench_score"),
        "battery_health_pct": metrics.get("battery_health_pct"),
        "recorded_at": now,
    }
    ticket[ph] = snap
    ticket["updated_at"] = now
    ticket["diff"] = compute_diff(ticket.get("before"), ticket.get("after"))
    data["tickets"][tid] = ticket
    _save_ledger(data, path)
    return {"ok": True, "ticket": ticket}


def get_ticket(ticket_id: str, path: Path | None = None) -> dict[str, Any]:
    data = _load_ledger(path)
    t = data["tickets"].get((ticket_id or "").strip())
    if not t:
        return {"ok": False, "error": f"Ticket '{ticket_id}' not found."}
    t["diff"] = compute_diff(t.get("before"), t.get("after"))
    return {"ok": True, "ticket": t}


def list_tickets(path: Path | None = None) -> dict[str, Any]:
    data = _load_ledger(path)
    items = sorted(data["tickets"].values(), key=lambda x: int(x.get("updated_at") or 0), reverse=True)
    return {"ok": True, "count": len(items), "tickets": items}


def render_diff_html(ticket: dict[str, Any]) -> str:
    diff = ticket.get("diff") or compute_diff(ticket.get("before"), ticket.get("after"))
    deltas = diff.get("deltas") or {}
    rows = []
    labels = {
        "cpu_temp_c": ("CPU Temp (°C)", "°C"),
        "gpu_temp_c": ("GPU Temp (°C)", "°C"),
        "ram_errors": ("RAM Errors", ""),
        "boot_time_s": ("Boot Time (s)", "s"),
        "bench_score": ("Bench Score", " pts"),
        "battery_health_pct": ("Battery Health (%)", "%"),
    }
    for k, (lbl, unit) in labels.items():
        if k in deltas:
            d = deltas[k]
            sign = "+" if d["delta"] > 0 else ""
            rows.append(
                f"<tr><td>{html.escape(lbl)}</td><td>{d['before']}{unit}</td>"
                f"<td>{d['after']}{unit}</td><td><strong>{sign}{d['delta']}{unit}</strong></td></tr>"
            )
    if "smart_health" in deltas:
        sd = deltas["smart_health"]
        rows.append(
            f"<tr><td>Storage SMART</td><td>{html.escape(str(sd['before']))}</td>"
            f"<td>{html.escape(str(sd['after']))}</td><td><strong>{'Changed' if sd['changed'] else 'Unchanged'}</strong></td></tr>"
        )
    rows_html = "\n".join(rows) or "<tr><td colspan='4'>Awaiting before/after telemetry pair.</td></tr>"
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
    @page {{ size: letter; margin: 0.65in; }}
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; color: #0f172a; font-size: 10.5pt; }}
    h1 {{ font-size: 18pt; border-bottom: 2px solid #2563eb; padding-bottom: 6px; margin-top: 0; }}
    .pill {{ display: inline-block; padding: 3px 10px; border-radius: 6px; background: #eff6ff; color: #1d4ed8; font-weight: 700; font-size: 9pt; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 14px; }}
    th, td {{ border: 1px solid #cbd5e1; padding: 8px 10px; text-align: left; }}
    th {{ background: #f8fafc; }}
    </style></head><body>
    <h1>Gemma Bench — Before / After Repair Certificate</h1>
    <p><span class="pill">Ticket: {html.escape(str(ticket.get('ticket_id')))}</span>
       <span class="pill">Outcome: {html.escape(str(diff.get('status')))}</span></p>
    <p><strong>Device:</strong> {html.escape(str(ticket.get('device_name') or ''))}
       &nbsp;|&nbsp; <strong>Notes:</strong> {html.escape(str(ticket.get('notes') or 'None'))}</p>
    <table>
      <thead><tr><th>Metric</th><th>Before Repair</th><th>After Repair</th><th>Delta</th></tr></thead>
      <tbody>{rows_html}</tbody>
    </table>
    </body></html>"""


def _minimal_pdf_fallback(title: str, lines: list[str]) -> bytes:
    """Pure-Python valid single-page PDF fallback if weasyprint is unavailable."""
    safe = [s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") for s in [title, *lines]]
    ops = ["BT", "/F1 12 Tf", "50 750 Td"]
    for idx, line in enumerate(safe[:40]):
        if idx > 0:
            ops.append("0 -18 Td")
        ops.append(f"({line}) Tj")
    ops.append("ET")
    stream = "\n".join(ops).encode("latin-1", errors="replace")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("ascii") + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii"))
    return bytes(out)


def export_diff_pdf(ticket_id: str, path: Path | None = None) -> tuple[bytes | None, str]:
    res = get_ticket(ticket_id, path)
    if not res.get("ok"):
        return None, str(res.get("error") or "Ticket not found.")
    ticket = res["ticket"]
    doc_html = render_diff_html(ticket)
    try:
        import weasyprint  # type: ignore

        pdf_bytes = weasyprint.HTML(string=doc_html).write_pdf()
        return pdf_bytes, ""
    except Exception:
        diff = ticket.get("diff") or {}
        lines = [f"Ticket: {ticket.get('ticket_id')} | Device: {ticket.get('device_name')} | Outcome: {diff.get('status')}"]
        for k, v in (diff.get("deltas") or {}).items():
            lines.append(f"{k}: before={v.get('before')} -> after={v.get('after')} (delta={v.get('delta', v.get('changed'))})")
        return _minimal_pdf_fallback("Gemma Bench Before/After Repair Certificate", lines), ""
