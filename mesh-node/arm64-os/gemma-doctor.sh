#!/usr/bin/env bash
# GemmaTurbo OS v4.3.4 — Unified gemma-doctor wrapper (auto-uses Studio venv Python when available)
set -euo pipefail
SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MESH_DIR="$(cd "${SELF_DIR}/.." && pwd)"
STUDIO_DIR="${GEMMA_STUDIO_DIR:-$HOME/.local/share/gemma-studio}"
DOC_PY="python3"
if [[ -x "${STUDIO_DIR}/.venv/bin/python" ]]; then
  DOC_PY="${STUDIO_DIR}/.venv/bin/python"
elif [[ -x "${STUDIO_DIR}/venv/bin/python" ]]; then
  DOC_PY="${STUDIO_DIR}/venv/bin/python"
fi
PYTHONPATH="${MESH_DIR}:${PYTHONPATH:-}" "$DOC_PY" - "$@" <<'PY'
import json, sys
from gemma_core.doctor import run_doctor
res = run_doctor()
if "--json" in sys.argv:
    print(json.dumps(res, indent=2))
else:
    s = res["summary"]
    print(f"GemmaTurbo OS Doctor v{res['os_version']} — {s['pass']} PASS · {s['warn']} WARN · {s['fail']} FAIL")
    for c in res["checks"]:
        print(f"  [{c['status']}] {c['name']}: {c['detail']}")
sys.exit(0 if res.get("ok") else 1)
PY
