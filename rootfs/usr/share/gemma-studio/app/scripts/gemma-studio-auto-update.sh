#!/usr/bin/env bash
# Gemma Suite v10.3.0 — Auto-Updater for Linux / Bazzite / Universal Blue (no sudo required)
# Checks GitHub Releases (slim420365/gemma-suite), verifies SHA-256, and updates in place
# while preserving user data, OAuth credentials, memory vault, and settings.

MODE="apply"
QUIET=0
for arg in "$@"; do
  case "$arg" in
    --check) MODE="check" ;;
    --force) MODE="force" ;;
    --quiet) QUIET=1 ;;
    -h|--help)
      echo "Usage: gemma-studio-auto-update [--check|--force] [--quiet]"
      exit 0
      ;;
  esac
done

log() {
  if [ "$QUIET" -eq 0 ]; then
    printf "%s\n" "$*"
  fi
}

INSTALL_DIR="${GEMMA_STUDIO_HOME:-$HOME/.local/share/gemma-studio}"
if [ -f "$INSTALL_DIR/app/VERSION" ]; then
  CURRENT_VER="$(tr -d ' \r\n' < "$INSTALL_DIR/app/VERSION")"
elif [ -f "$INSTALL_DIR/VERSION" ]; then
  CURRENT_VER="$(tr -d ' \r\n' < "$INSTALL_DIR/VERSION")"
else
  CURRENT_VER="0.0.0"
fi

API_URL="https://api.github.com/repos/slim420365/gemma-suite/releases/latest"

python3 - "$MODE" "$QUIET" "$INSTALL_DIR" "$CURRENT_VER" "$API_URL" << 'PYEOF'
import hashlib, json, os, shutil, stat, sys, tempfile, urllib.request, zipfile
from pathlib import Path

mode, quiet_s, install_dir_s, current_ver, api_url = sys.argv[1:6]
quiet = quiet_s == "1"
install_dir = Path(install_dir_s)

def log(msg):
    if not quiet:
        print(msg, flush=True)

def ver_tuple(v):
    nums = []
    for part in v.lstrip("vV").split("."):
        try:
            nums.append(int("".join(c for c in part if c.isdigit()) or "0"))
        except ValueError:
            nums.append(0)
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums[:3])

try:
    req = urllib.request.Request(api_url, headers={"User-Agent": "GemmaStudio-AutoUpdater/10.3.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        rel = json.loads(resp.read().decode("utf-8"))
except Exception as e:
    log(f"[Gemma Studio] Could not reach GitHub Releases ({e}). Skipping update.")
    sys.exit(0)

latest_tag = str(rel.get("tag_name", "")).strip()
latest_ver = latest_tag.lstrip("vV")
if not latest_ver:
    log("[Gemma Studio] No latest release tag found. Skipping.")
    sys.exit(0)

if mode != "force" and ver_tuple(latest_ver) <= ver_tuple(current_ver):
    log(f"[Gemma Studio] Up to date (v{current_ver}).")
    sys.exit(0)

assets = {a.get("name", ""): a.get("browser_download_url", "") for a in rel.get("assets", [])}
zip_name = f"gemma-studio-v{latest_ver}.zip"
sha_name = f"{zip_name}.sha256"
zip_url = assets.get(zip_name)
sha_url = assets.get(sha_name)

if not zip_url:
    log(f"[Gemma Studio] Release {latest_tag} does not include {zip_name}. Skipping.")
    sys.exit(0)

if mode == "check":
    print(f"[Gemma Studio] Update available: v{current_ver} -> v{latest_ver}")
    sys.exit(0)

log(f"[Gemma Studio] Updating v{current_ver} -> v{latest_ver}...")
with tempfile.TemporaryDirectory(prefix="gemma_upd_") as td:
    td_path = Path(td)
    zip_path = td_path / zip_name
    req_z = urllib.request.Request(zip_url, headers={"User-Agent": "GemmaStudio-AutoUpdater/10.3.0"})
    with urllib.request.urlopen(req_z, timeout=120) as r, open(zip_path, "wb") as f:
        shutil.copyfileobj(r, f)

    actual_sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    if sha_url:
        req_s = urllib.request.Request(sha_url, headers={"User-Agent": "GemmaStudio-AutoUpdater/10.3.0"})
        with urllib.request.urlopen(req_s, timeout=20) as r:
            expected_sha = r.read().decode("utf-8").strip().split()[0].lower()
        if actual_sha.lower() != expected_sha:
            print(f"[Gemma Studio] SHA-256 mismatch! Expected {expected_sha}, got {actual_sha}. Aborting safely.")
            sys.exit(1)
        log(f"[Gemma Studio] SHA-256 verified ({actual_sha[:12]}...).")

    ext_dir = td_path / "extract"
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(ext_dir)

    # Locate inner gemma-studio-v* directory
    src_root = ext_dir / f"gemma-studio-v{latest_ver}"
    if not src_root.is_dir():
        candidates = [p for p in ext_dir.iterdir() if p.is_dir()]
        src_root = candidates[0] if candidates else ext_dir

    install_dir.mkdir(parents=True, exist_ok=True)
    # Preserve user data/config directories
    preserve = {"data", "vault", "profiles", "credentials.json", "token.json", ".env", "user_config.json"}
    src_app = src_root / "app"
    dst_app = install_dir / "app" if (install_dir / "app").is_dir() or not (install_dir / "backend").is_dir() else install_dir
    if src_app.is_dir():
        dst_app.mkdir(parents=True, exist_ok=True)
        for item in src_app.rglob("*"):
            if item.is_file():
                rel_p = item.relative_to(src_app)
                if rel_p.parts[0] in preserve:
                    continue
                target = dst_app / rel_p
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, target)
                if item.suffix in {".sh", ".command"}:
                    os.chmod(target, stat.S_IMODE(target.stat().st_mode) | 0o755)

    # Keep ~/.local/bin/gemma-studio-auto-update fresh
    upd_src = src_root / "app" / "scripts" / "gemma-studio-auto-update.sh"
    upd_bin = Path.home() / ".local" / "bin" / "gemma-studio-auto-update"
    if upd_src.is_file():
        upd_bin.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(upd_src, upd_bin)
        os.chmod(upd_bin, 0o755)

    print(f"[Gemma Studio] Successfully updated v{current_ver} -> v{latest_ver} (user data preserved).")
PYEOF
