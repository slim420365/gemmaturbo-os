#!/usr/bin/env python3
"""GemmaTurbo OS v4.3.4 — Lightweight Cross-VLAN UDP 48420 Discovery Relay Helper."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gemma_core.discovery_relay import (  # noqa: E402
    add_relay_target,
    list_relay_targets,
    remove_relay_target,
    send_unicast_discovery_probe,
)


def main() -> int:
    ap = argparse.ArgumentParser(description="GemmaTurbo OS Cross-VLAN UDP 48420 Discovery Relay")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("list")
    p_add = sub.add_parser("add")
    p_add.add_argument("host")
    p_add.add_argument("--port", type=int, default=48420)
    p_add.add_argument("--label", default="")
    p_rm = sub.add_parser("remove")
    p_rm.add_argument("host")
    p_pr = sub.add_parser("probe")
    p_pr.add_argument("--timeout", type=float, default=0.5)
    args = ap.parse_args()

    if args.cmd == "add":
        res = add_relay_target(args.host, args.port, args.label)
    elif args.cmd == "remove":
        res = remove_relay_target(args.host)
    elif args.cmd == "probe":
        res = send_unicast_discovery_probe(timeout=args.timeout)
    else:
        res = list_relay_targets()
    print(json.dumps(res, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
