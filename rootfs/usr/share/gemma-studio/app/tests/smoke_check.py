#!/usr/bin/env python3
"""Gemma Suite automated pre-release smoke test script.

Validates packaged Gemma Studio and Gemma Bench .zip archives without launching
a GUI or modifying user config files:
  1. Zip integrity (testzip()) + VERSION presence
  2. Python bytecode compilation (py_compile) for every .py file
  3. Cross-module AST attribute check (catches typos like _load_creds / find_adb_binary)
  4. Wayland/X11 guard (fails if overrideredirect(True) slips back in)
  5. Shell script syntax check (bash -n)
  6. JS syntax check (node --check) when Node.js is installed
  7. Live Gemma Studio backend package import & FastAPI route count
  8. Live blank v8.0.0 update_config.json migration check
  9. Exact-filename .sha256 sidecar matching verification

Usage:
    python3 smoke_check.py path/to/gemma-studio-v8.x.y.zip [path/to/gemma-bench-v4.x.y.zip]
"""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
import py_compile
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path


def _find_root(extracted_dir: Path) -> Path:
    entries = [p for p in extracted_dir.iterdir() if p.is_dir() and p.name != "__MACOSX"]
    return entries[0] if len(entries) == 1 else extracted_dir


def _check_ast_refs(py_files: list[Path]) -> list[str]:
    local_modules: dict[str, set[str]] = {}
    for pf in py_files:
        tree = ast.parse(pf.read_text(encoding="utf-8"), filename=str(pf))
        defs: set[str] = set()
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                defs.add(node.name)
            elif isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Name):
                        defs.add(t.id)
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                defs.add(node.target.id)
        local_modules[pf.stem] = defs

    broken: list[str] = []
    for pf in py_files:
        tree = ast.parse(pf.read_text(encoding="utf-8"), filename=str(pf))
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                mod = node.value.id
                if mod in local_modules and node.attr not in local_modules[mod]:
                    broken.append(f"{pf.name}:{node.lineno} -> {mod}.{node.attr}")
    return broken


def _check_sidecar_parity(zip_path: Path) -> str:
    actual = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    sidecar = zip_path.with_name(f"{zip_path.name}.sha256")
    if sidecar.exists():
        recorded = sidecar.read_text(encoding="utf-8").strip().split()[0]
        if recorded != actual:
            raise AssertionError(f"SHA-256 sidecar mismatch for {zip_path.name}: {recorded} != {actual}")
        return f"PASS (matches .sha256 sidecar: {actual[:12]}...)"
    return f"INFO (no sidecar present; sha256={actual[:12]}...)"


def _check_node_js(files: list[Path], tmp_dir: Path) -> list[str]:
    if shutil.which("node") is None:
        return ["SKIP (node not installed)"]
    results: list[str] = []
    for f in files:
        if f.suffix == ".js":
            r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
            if r.returncode != 0:
                raise AssertionError(f"JS syntax error in {f.name}: {r.stderr.strip()}")
            results.append(f"OK:{f.name}")
        elif f.suffix == ".html":
            scripts = re.findall(r"<script[^>]*>(.*?)</script>", f.read_text(encoding="utf-8"), re.S)
            for idx, sc in enumerate(scripts):
                if not sc.strip():
                    continue
                tmp_js = tmp_dir / f"{f.stem}_{idx}.js"
                tmp_js.write_text(sc, encoding="utf-8")
                r = subprocess.run(["node", "--check", str(tmp_js)], capture_output=True, text=True)
                if r.returncode != 0:
                    raise AssertionError(f"Inline JS syntax error in {f.name}#{idx}: {r.stderr.strip()}")
                results.append(f"OK:{f.name}#{idx}")
    return results


def _check_common(zip_path: Path, is_studio: bool) -> None:
    print(f"\n=== Checking {zip_path.name} ({'Studio' if is_studio else 'Bench'}) ===")
    print("  SHA-256:", _check_sidecar_parity(zip_path))

    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        with zipfile.ZipFile(zip_path, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                raise AssertionError(f"Corrupt zip entry: {bad}")
            file_count = len(zf.namelist())
            zf.extractall(td_path)

        root = _find_root(td_path)
        ver_file = root / "app/VERSION" if is_studio else root / "VERSION"
        if not ver_file.exists():
            raise AssertionError(f"Missing VERSION file at {ver_file.relative_to(root)}")
        print(f"  Zip OK: {file_count} files | VERSION={ver_file.read_text(encoding='utf-8').strip()}")

        # Python compile + AST + overrideredirect check
        py_files = sorted(root.rglob("*.py"))
        ovr_hits: list[str] = []
        for pf in py_files:
            py_compile.compile(str(pf), doraise=True)
            if pf.resolve() == Path(__file__).resolve() or "tests" in pf.relative_to(root).parts:
                continue
            for i, line in enumerate(pf.read_text(encoding="utf-8").splitlines(), 1):
                if "overrideredirect(True)" in line and not line.strip().startswith("#"):
                    ovr_hits.append(f"{pf.relative_to(root)}:{i}")
        broken = _check_ast_refs(py_files)
        if broken:
            raise AssertionError(f"Broken cross-module AST refs: {broken}")
        if ovr_hits:
            raise AssertionError(f"overrideredirect(True) detected (breaks Wayland clicks): {ovr_hits}")
        print(f"  Python OK: {len(py_files)} files | 0 AST broken refs | 0 overrideredirect(True)")

        # Shell script check
        sh_files = sorted(root.rglob("*.sh"))
        for sh in sh_files:
            txt = sh.read_text(encoding="utf-8")
            if not txt.startswith("#!"):
                raise AssertionError(f"Missing shebang in {sh.relative_to(root)}")
            r = subprocess.run(["bash", "-n", str(sh)], capture_output=True, text=True)
            if r.returncode != 0:
                raise AssertionError(f"bash -n failed for {sh.name}: {r.stderr.strip()}")
        print(f"  Shell OK: {len(sh_files)} scripts pass bash -n")

        # Verify gemma-studio-install.sh copies all top-level app/*.py modules
        if is_studio:
            inst_sh = (root / "app/scripts/gemma-studio-install.sh").read_text(encoding="utf-8")
            missing_copies = [
                pf.name for pf in sorted((root / "app").glob("*.py"))
                if pf.name not in inst_sh
            ]
            if missing_copies:
                raise AssertionError(f"gemma-studio-install.sh forgets to copy app/*.py: {missing_copies}")
            print(f"  Installer copy parity OK: all {len(list((root / 'app').glob('*.py')))} app/*.py files copied")

        # JS syntax check
        js_targets = (
            [root / "app/frontend/app.js"]
            if is_studio
            else [p for p in (root / "ui/index.html", root / "Gemma-Bench-Mobile.html") if p.exists()]
        )
        js_res = _check_node_js(js_targets, td_path)
        print(f"  JS OK: {', '.join(js_res)}")

        # Studio-specific live import & updater migration checks
        if is_studio:
            app_dir = root / "app"
            fake_home = td_path / "fake_home"
            cfg_dir = fake_home / ".config" / "gemma-studio"
            cfg_dir.mkdir(parents=True, exist_ok=True)
            orig_cfg = (app_dir / "update_config.json").read_text(encoding="utf-8")
            (app_dir / "update_config.json").write_text(
                json.dumps({"feed_url": "", "channel": "stable", "auto_check": True}), encoding="utf-8"
            )
            (cfg_dir / "update_config.json").write_text(json.dumps({"feed_url": ""}), encoding="utf-8")

            old_home = os.environ.get("HOME")
            os.environ["HOME"] = str(fake_home)
            sys.path.insert(0, str(app_dir))
            try:
                spec = importlib.util.spec_from_file_location("gs_updater_smoke", app_dir / "gemma_studio_updater.py")
                assert spec and spec.loader
                umod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(umod)
                cfg = umod.load_update_config()
                if not str(cfg.get("feed_url", "")).startswith("https://api.github.com/repos/"):
                    raise AssertionError(f"Updater did not migrate blank feed_url: {cfg}")
                print(f"  Updater migration OK: {cfg['feed_url']}")

                (app_dir / "update_config.json").write_text(orig_cfg, encoding="utf-8")
                main_mod = __import__("backend.main", fromlist=["app"])
                route_count = len(getattr(main_mod.app, "routes", []))
                print(f"  Backend import OK: {route_count} FastAPI routes registered")
            finally:
                if old_home is not None:
                    os.environ["HOME"] = old_home
                if str(app_dir) in sys.path:
                    sys.path.remove(str(app_dir))


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__.strip())
        return 2
    for arg in argv[1:]:
        p = Path(arg).expanduser().resolve()
        if not p.is_file():
            print(f"FAIL: File not found: {p}", file=sys.stderr)
            return 2
        is_studio = "studio" in p.name.lower()
        _check_common(p, is_studio=is_studio)
    print("\nALL SMOKE CHECKS PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
