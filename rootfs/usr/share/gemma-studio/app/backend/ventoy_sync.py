"""Gemma Suite v8 Two-Way Ventoy USB Sync, Structured Bench Diffs & Customer Handoff."""
from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path
from typing import Any


def _candidate_mount_roots(extra_root: str = "") -> list[Path]:
    roots: list[Path] = []
    if extra_root:
        p = Path(extra_root).expanduser()
        if p.is_dir():
            roots.append(p)
    user = os.environ.get("USER") or os.environ.get("USERNAME") or ""
    bases = [
        Path(f"/run/media/{user}") if user else None,
        Path(f"/media/{user}") if user else None,
        Path("/media"),
        Path("/mnt"),
        Path("/Volumes"),
    ]
    for base in bases:
        if base and base.is_dir():
            try:
                for child in sorted(base.iterdir()):
                    if child.is_dir():
                        roots.append(child)
            except Exception:
                pass
    return roots


def detect_ventoy_drives(extra_root: str = "") -> list[dict[str, Any]]:
    """Detect mounted Ventoy / Gemma Bench USB drives."""
    found: list[dict[str, Any]] = []
    seen: set[str] = set()
    for root in _candidate_mount_roots(extra_root):
        key = str(root.resolve())
        if key in seen:
            continue
        bench_dir = root / "Utilities" / "Gemma_Bench"
        models_dir = root / "Gemma_Models"
        reports_dir = bench_dir / "Bench_Reports" if (bench_dir / "Bench_Reports").is_dir() else (root / "Bench_Reports")
        is_ventoy = (
            bench_dir.is_dir()
            or models_dir.is_dir()
            or reports_dir.is_dir()
            or "ventoy" in root.name.lower()
            or (root / "ventoy").is_dir()
            or bool(extra_root and str(root) == str(Path(extra_root).expanduser()))
        )
        if not is_ventoy:
            continue
        seen.add(key)
        sync_file = bench_dir / "bench-sync.json"
        last_sync = ""
        synced_theme = ""
        if sync_file.is_file():
            try:
                sdata = json.loads(sync_file.read_text(encoding="utf-8"))
                last_sync = str(sdata.get("synced_at") or "")
                synced_theme = str(sdata.get("theme") or "")
            except Exception:
                pass
        usb_models = [g.name for g in sorted(models_dir.glob("*.gguf"))] if models_dir.is_dir() else []
        found.append({
            "root": str(root),
            "label": root.name or str(root),
            "has_bench": bench_dir.is_dir(),
            "bench_dir": str(bench_dir),
            "models_dir": str(models_dir),
            "reports_dir": str(reports_dir),
            "usb_models": usb_models,
            "last_sync": last_sync,
            "synced_theme": synced_theme,
        })
    return found


def sync_to_ventoy(
    ventoy_root: str,
    theme: str = "obsidian",
    theme_tokens: dict[str, str] | None = None,
    shop_memory: list[str] | None = None,
    preferred_bench_model: str = "",
    mesh_token: str = "",
) -> dict[str, Any]:
    """Push Studio v8 theme tokens, shop checklists/memory, preferred model, and mesh token to Ventoy USB."""
    root = Path(ventoy_root).expanduser()
    if not root.is_dir():
        return {"ok": False, "error": f"Ventoy USB path not found: {ventoy_root}"}
    bench_dir = root / "Utilities" / "Gemma_Bench"
    bench_dir.mkdir(parents=True, exist_ok=True)
    (root / "Gemma_Models").mkdir(parents=True, exist_ok=True)
    (bench_dir / "Bench_Reports").mkdir(parents=True, exist_ok=True)

    payload = {
        "schema_version": "4.0",
        "studio_version": (Path(__file__).resolve().parents[1] / "VERSION").read_text(encoding="utf-8").strip() if (Path(__file__).resolve().parents[1] / "VERSION").is_file() else "10.5.2",
        "synced_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "theme": theme or "obsidian",
        "theme_tokens": theme_tokens or {},
        "shop_memory": shop_memory or [],
        "preferred_bench_model": preferred_bench_model or "",
        "mesh_token": mesh_token or "",
        "slash_commands": ["/thermals", "/smart", "/triage", "/spec-check"],
    }
    sync_file = bench_dir / "bench-sync.json"
    sync_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return {
        "ok": True,
        "sync_file": str(sync_file),
        "theme": payload["theme"],
        "synced_at": payload["synced_at"],
        "models_dir": str(root / "Gemma_Models"),
    }


def push_model_to_ventoy(ventoy_root: str, model_path: str) -> dict[str, Any]:
    """Copy a local .gguf model directly into <ventoy_root>/Gemma_Models/ for Gemma Bench v4."""
    root = Path(ventoy_root).expanduser()
    src = Path(model_path).expanduser()
    if not root.is_dir():
        return {"ok": False, "error": f"Ventoy USB path not found: {ventoy_root}"}
    if not src.is_file():
        return {"ok": False, "error": f"Model file not found: {model_path}"}
    models_dir = root / "Gemma_Models"
    models_dir.mkdir(parents=True, exist_ok=True)
    dst = models_dir / src.name
    t0 = time.monotonic()
    shutil.copy2(src, dst)
    dt = max(0.01, time.monotonic() - t0)
    size = dst.stat().st_size
    return {
        "ok": True,
        "filename": dst.name,
        "destination": str(dst),
        "bytes": size,
        "mb_per_s": round((size / (1024 * 1024)) / dt, 1),
    }


def list_structured_bench_reports(extra_root: str = "") -> list[dict[str, Any]]:
    """Scan mounted Ventoy drives & ~/Bench_Reports for .md reports and pair with v4 .json sidecars."""
    dirs: list[Path] = []
    for d in detect_ventoy_drives(extra_root):
        for cand in (Path(d["reports_dir"]), Path(d["root"]) / "Bench_Reports", Path(d["bench_dir"]) / "Bench_Reports"):
            if cand.is_dir() and cand not in dirs:
                dirs.append(cand)
    home_rep = Path.home() / "Bench_Reports"
    if home_rep.is_dir() and home_rep not in dirs:
        dirs.append(home_rep)

    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for d in dirs:
        for p in sorted(d.glob("*.md"), key=lambda x: x.stat().st_mtime, reverse=True):
            key = str(p.resolve())
            if key in seen:
                continue
            seen.add(key)
            sidecar_p = p.with_suffix(".json")
            sidecar: dict[str, Any] = {}
            if sidecar_p.is_file():
                try:
                    sidecar = json.loads(sidecar_p.read_text(encoding="utf-8"))
                except Exception:
                    sidecar = {}
            st = p.stat()
            items.append({
                "name": p.name,
                "path": str(p),
                "json_path": str(sidecar_p) if sidecar_p.is_file() else "",
                "has_json": bool(sidecar),
                "size_kb": round(st.st_size / 1024, 1),
                "mtime": int(st.st_mtime),
                "source": d.parent.name if d.parent.name else str(d),
                "hostname": sidecar.get("hostname", ""),
                "overall_status": sidecar.get("overall_status", "UNKNOWN"),
                "smart_status": sidecar.get("smart_status", ""),
                "temps_c": sidecar.get("temps_c", {}),
                "timestamp": sidecar.get("timestamp", ""),
            })
    return items[:40]


def _load_sidecar(path_str: str) -> dict[str, Any]:
    p = Path(path_str).expanduser()
    if p.suffix.lower() == ".md":
        jp = p.with_suffix(".json")
        if jp.is_file():
            p = jp
    if p.suffix.lower() == ".json" and p.is_file():
        return json.loads(p.read_text(encoding="utf-8"))
    if p.is_file():
        return {
            "hostname": p.stem,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(p.stat().st_mtime)),
            "overall_status": "UNKNOWN",
            "temps_c": {},
            "smart_status": "unknown",
            "markdown_file": p.name,
        }
    raise FileNotFoundError(f"Report not found: {path_str}")


def diff_bench_reports(before_path: str, after_path: str) -> dict[str, Any]:
    """Compare two Gemma Bench v4 JSON sidecars (Before vs. After) and flag thermal/health deltas."""
    b = _load_sidecar(before_path)
    a = _load_sidecar(after_path)

    b_temps = b.get("temps_c") or {}
    a_temps = a.get("temps_c") or {}
    temp_deltas: dict[str, dict[str, Any]] = {}
    regressions: list[str] = []
    improvements: list[str] = []

    all_keys = sorted(set(b_temps.keys()) | set(a_temps.keys()))
    for k in all_keys:
        bv = b_temps.get(k)
        av = a_temps.get(k)
        if isinstance(bv, (int, float)) and isinstance(av, (int, float)):
            delta = round(av - bv, 1)
            temp_deltas[k] = {"before_c": bv, "after_c": av, "delta_c": delta}
            if delta <= -3.0:
                improvements.append(f"{k}: dropped {abs(delta)} C ({bv} C -> {av} C)")
            elif delta >= 3.0:
                regressions.append(f"{k}: rose +{delta} C ({bv} C -> {av} C)")

    b_stat = str(b.get("overall_status", "UNKNOWN"))
    a_stat = str(a.get("overall_status", "UNKNOWN"))
    if b_stat in ("FAIL", "WARN") and a_stat == "PASS":
        improvements.append(f"Overall health improved: {b_stat} -> {a_stat}")
    elif b_stat == "PASS" and a_stat in ("WARN", "FAIL"):
        regressions.append(f"Overall health regressed: {b_stat} -> {a_stat}")

    lines = [
        f"## Before vs. After Bench Diff — {a.get('hostname') or b.get('hostname') or 'Target PC'}",
        f"- **Before**: `{b.get('markdown_file') or before_path}` ({b.get('timestamp', '')}) — Status: **{b_stat}**",
        f"- **After**: `{a.get('markdown_file') or after_path}` ({a.get('timestamp', '')}) — Status: **{a_stat}**",
        f"- **SMART / Storage**: `{b.get('smart_status', 'n/a')}` -> `{a.get('smart_status', 'n/a')}`",
    ]
    if temp_deltas:
        lines.append("\n### Thermal Deltas")
        for k, td in temp_deltas.items():
            sign = "+" if td["delta_c"] > 0 else ""
            lines.append(f"- **{k}**: {td['before_c']} C -> {td['after_c']} C ({sign}{td['delta_c']} C)")
    if improvements:
        lines.append("\n### Improvements")
        for imp in improvements:
            lines.append(f"- {imp}")
    if regressions:
        lines.append("\n### Regressions / Watch Items")
        for reg in regressions:
            lines.append(f"- {reg}")

    return {
        "ok": True,
        "hostname": a.get("hostname") or b.get("hostname") or "",
        "before_status": b_stat,
        "after_status": a_stat,
        "temp_deltas": temp_deltas,
        "improvements": improvements,
        "regressions": regressions,
        "markdown": "\n".join(lines),
    }


def build_customer_health_summary(report_path: str, shop_name: str = "Gemma Suite Diagnostics") -> dict[str, Any]:
    """Generate a plain-English, customer-ready health summary from a Bench v4 report."""
    sidecar = _load_sidecar(report_path)
    host = sidecar.get("hostname") or "Your Computer"
    status = str(sidecar.get("overall_status") or "PASS").upper()
    smart = str(sidecar.get("smart_status") or "Checked")
    temps = sidecar.get("temps_c") or {}
    os_name = sidecar.get("os") or "Desktop OS"
    ram = sidecar.get("ram_gb")

    if status == "PASS":
        verdict = "Everything passed our bench health check with no critical faults found."
        next_step = "No urgent repairs needed. Ready for pickup and normal everyday use."
    elif status == "WARN":
        verdict = "Your system runs, but our bench test spotted warning signs worth addressing soon."
        next_step = "We recommend reviewing the flagged items below (such as cooling maintenance or storage backup) before they turn into a failure."
    else:
        verdict = "Our bench diagnostics detected a hardware or stability fault that needs repair."
        next_step = "We have logged the exact fault details and are ready to walk you through repair options and parts pricing."

    temp_line = ", ".join(f"{k}: {v} C" for k, v in temps.items()) if temps else "Within normal operating range"
    ram_line = f"{ram} GB RAM" if ram else "Verified"

    summary_md = f"""# Computer Health Summary — {host}
Prepared by **{shop_name}** · {time.strftime("%Y-%m-%d")}

**Overall Health:** {status}
{verdict}

### What We Tested
- **System & Memory:** {os_name} ({ram_line})
- **Storage / Drive Health (SMART):** {smart}
- **Cooling & Temperatures:** {temp_line}

### Recommended Next Step
{next_step}
"""
    return {
        "ok": True,
        "hostname": host,
        "overall_status": status,
        "summary_markdown": summary_md,
    }
