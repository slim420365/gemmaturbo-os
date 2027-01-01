#!/usr/bin/env python3
"""Gemma Suite v12.3.4 — Unified `gemma-doctor` CLI."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_DIR = ROOT / "app"
if APP_DIR.is_dir():
    sys.path.insert(0, str(APP_DIR))

from gemma_core.doctor import run_doctor  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Gemma Suite Unified Doctor")
    ap.add_argument("--json", action="store_true", help="Emit JSON diagnostics")
    args = ap.parse_args()
    res = run_doctor(APP_DIR if APP_DIR.is_dir() else None)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        s = res["summary"]
        print(f"Gemma Doctor v{res['version']} — {s['pass']} PASS · {s['warn']} WARN · {s['fail']} FAIL")
        for c in res["checks"]:
            print(f"  [{c['status']}] {c['name']}: {c['detail']}")
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
