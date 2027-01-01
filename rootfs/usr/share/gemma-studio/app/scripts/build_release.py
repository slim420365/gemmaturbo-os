#!/usr/bin/env python3
"""Single-source release builder for Gemma Suite (Studio + Bench).

Packages clean zips (excluding __pycache__ / .pyc), computes SHA-256 sidecars,
writes a standalone external update-manifest.json (so clients never rely only on
GitHub's 60 req/hr unauthenticated API), runs smoke_check.py, and prints a
ready-to-paste GitHub Release markdown table.

Usage:
    python3 build_release.py \
      --studio-dir path/to/gemma-studio-v10.5.2 \
      --bench-dir path/to/gemma-bench-v4.1.2 \
      --out-dir path/to/output \
      [--repo slim420365/gemma-suite] \
      [--smoke-script path/to/smoke_check.py]
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path


def _zip_dir(src_dir: Path, zip_path: Path, root_name: str) -> tuple[int, int, str]:
    count = 0
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for item in sorted(src_dir.rglob("*")):
            if item.is_dir():
                continue
            rel = item.relative_to(src_dir)
            if "__pycache__" in rel.parts or item.suffix == ".pyc":
                continue
            zf.write(item, arcname=str(Path(root_name) / rel))
            count += 1
    with zipfile.ZipFile(zip_path, "r") as zf:
        bad = zf.testzip()
        if bad is not None:
            raise RuntimeError(f"Corrupt zip entry in {zip_path.name}: {bad}")
    sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    sidecar = zip_path.with_name(f"{zip_path.name}.sha256")
    sidecar.write_text(f"{sha}  {zip_path.name}\n", encoding="utf-8")
    return zip_path.stat().st_size, count, sha


def main() -> int:
    ap = argparse.ArgumentParser(description="Build Gemma Suite release archives and manifest.")
    ap.add_argument("--studio-dir", required=True, type=Path)
    ap.add_argument("--bench-dir", required=True, type=Path)
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--repo", default="slim420365/gemma-suite")
    ap.add_argument("--notes", default="")
    ap.add_argument("--smoke-script", type=Path, default=None)
    args = ap.parse_args()

    studio_dir = args.studio_dir.expanduser().resolve()
    bench_dir = args.bench_dir.expanduser().resolve()
    out_dir = args.out_dir.expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    studio_ver = (studio_dir / "app/VERSION").read_text(encoding="utf-8").strip()
    bench_ver = (bench_dir / "VERSION").read_text(encoding="utf-8").strip()

    studio_name = f"gemma-studio-v{studio_ver}.zip"
    bench_name = f"gemma-bench-v{bench_ver}.zip"
    studio_zip = out_dir / studio_name
    bench_zip = out_dir / bench_name

    s_bytes, s_files, s_sha = _zip_dir(studio_dir, studio_zip, f"gemma-studio-v{studio_ver}")
    b_bytes, b_files, b_sha = _zip_dir(bench_dir, bench_zip, f"gemma-bench-v{bench_ver}")

    today = dt.date.today().isoformat()
    base_dl = f"https://github.com/{args.repo}/releases/download/v{studio_ver}"
    manifest = {
        "version": studio_ver,
        "download_url": f"{base_dl}/{studio_name}",
        "asset_name": studio_name,
        "size_bytes": s_bytes,
        "file_count": s_files,
        "sha256": s_sha,
        "published_at": today,
        "notes": args.notes or f"Gemma Studio v{studio_ver} and Gemma Bench v{bench_ver}.",
        "bench": {
            "version": bench_ver,
            "download_url": f"{base_dl}/{bench_name}",
            "asset_name": bench_name,
            "size_bytes": b_bytes,
            "file_count": b_files,
            "sha256": b_sha,
        },
    }
    manifest_path = out_dir / "update-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    smoke = args.smoke_script or (studio_dir / "tests/smoke_check.py")
    if smoke.is_file():
        print(f"Running {smoke.name}...")
        r = subprocess.run([sys.executable, str(smoke), str(studio_zip), str(bench_zip)], text=True)
        if r.returncode != 0:
            return r.returncode

    print("\n=== Ready-to-Paste GitHub Release Table ===")
    print("| Artifact | Version | Size | Files | SHA-256 |")
    print("| :--- | :--- | ---: | ---: | :--- |")
    print(f"| `{studio_name}` | `v{studio_ver}` | {s_bytes:,} B | {s_files} | `{s_sha}` |")
    print(f"| `{bench_name}` | `v{bench_ver}` | {b_bytes:,} B | {b_files} | `{b_sha}` |")
    print(f"\nExternal manifest written to: {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
