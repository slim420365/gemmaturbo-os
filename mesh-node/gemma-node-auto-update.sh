#!/bin/sh
# Gemma Suite v10.3.0 — Fleet Node Overlay Auto-Updater (Alpine/OpenRC, systemd, Termux, handheld Linux)
# Pulls the newest gemma-node-overlay-vX.Y.Z.tar.gz from slim420365/gemmaturbo-os, verifies SHA-256,
# updates node scripts in place (preserving local config/keys), and restarts the node agent if running.

MODE="apply"
QUIET=0
for arg in "$@"; do
  case "$arg" in
    --check) MODE="check" ;;
    --force) MODE="force" ;;
    --quiet) QUIET=1 ;;
    -h|--help)
      echo "Usage: gemma-node-auto-update.sh [--check|--force] [--quiet]"
      exit 0
      ;;
  esac
done

NODE_DIR="${GEMMA_NODE_DIR:-$HOME/.local/share/gemma-node}"
VER_FILE="$NODE_DIR/OVERLAY_VERSION"
CURRENT_VER="0.0.0"
if [ -f "$VER_FILE" ]; then
  CURRENT_VER="$(tr -d ' \r\n' < "$VER_FILE")"
fi

python3 - "$MODE" "$QUIET" "$NODE_DIR" "$CURRENT_VER" << 'PYEOF'
import hashlib, json, os, re, shutil, stat, subprocess, sys, tarfile, tempfile, urllib.request
from pathlib import Path

mode, quiet_s, node_dir_s, current_ver = sys.argv[1:5]
quiet = quiet_s == "1"
node_dir = Path(node_dir_s)

def log(msg):
    if not quiet:
        print(msg, flush=True)

def ver_tuple(v):
    nums = []
    for part in str(v).lstrip("vV").split("."):
        try:
            nums.append(int("".join(c for c in part if c.isdigit()) or "0"))
        except ValueError:
            nums.append(0)
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums[:3])

api_url = "https://api.github.com/repos/slim420365/gemmaturbo-os/releases"
try:
    req = urllib.request.Request(api_url, headers={"User-Agent": "GemmaNode-AutoUpdater/10.3.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        releases = json.loads(r.read().decode("utf-8"))
except Exception as e:
    log(f"[Gemma Node] Could not reach GitHub ({e}). Skipping.")
    sys.exit(0)

best = None
pat = re.compile(r"^gemma-node-overlay-v([0-9]+\.[0-9]+\.[0-9]+)\.tar\.gz$")
for rel in releases:
    assets = {a.get("name", ""): a.get("browser_download_url", "") for a in rel.get("assets", [])}
    for name, url in assets.items():
        m = pat.match(name)
        if m:
            v = m.group(1)
            vt = ver_tuple(v)
            sha_url = assets.get(f"{name}.sha256", "")
            if best is None or vt > best[0]:
                best = (vt, v, name, url, sha_url)

if not best:
    log("[Gemma Node] No node overlay tarball found on GitHub Releases.")
    sys.exit(0)

_, latest_ver, tar_name, tar_url, sha_url = best
if mode != "force" and ver_tuple(latest_ver) <= ver_tuple(current_ver):
    log(f"[Gemma Node] Up to date (overlay v{current_ver}).")
    sys.exit(0)

if mode == "check":
    print(f"[Gemma Node] Overlay update available: v{current_ver} -> v{latest_ver}")
    sys.exit(0)

log(f"[Gemma Node] Updating overlay v{current_ver} -> v{latest_ver}...")
with tempfile.TemporaryDirectory(prefix="gemma_node_upd_") as td:
    td_p = Path(td)
    tar_p = td_p / tar_name
    req_t = urllib.request.Request(tar_url, headers={"User-Agent": "GemmaNode-AutoUpdater/10.3.0"})
    with urllib.request.urlopen(req_t, timeout=60) as r, open(tar_p, "wb") as f:
        shutil.copyfileobj(r, f)

    actual_sha = hashlib.sha256(tar_p.read_bytes()).hexdigest()
    if sha_url:
        req_s = urllib.request.Request(sha_url, headers={"User-Agent": "GemmaNode-AutoUpdater/10.3.0"})
        with urllib.request.urlopen(req_s, timeout=20) as r:
            expected_sha = r.read().decode("utf-8").strip().split()[0].lower()
        if actual_sha.lower() != expected_sha:
            print(f"[Gemma Node] SHA-256 mismatch! Expected {expected_sha}, got {actual_sha}. Aborting.")
            sys.exit(1)
        log(f"[Gemma Node] SHA-256 verified ({actual_sha[:12]}...).")

    ext_p = td_p / "extract"
    ext_p.mkdir(parents=True, exist_ok=True)
    with tarfile.open(tar_p, "r:gz") as tf:
        tf.extractall(ext_p)

    src_root = next(ext_p.rglob("mesh-node"), ext_p)
    node_dir.mkdir(parents=True, exist_ok=True)
    preserve = {"node.env", "pairing.json", "cluster_token", "config.json"}
    for item in src_root.rglob("*"):
        if item.is_file():
            rel_p = item.relative_to(src_root)
            if rel_p.name in preserve:
                continue
            dst = node_dir / rel_p
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, dst)
            if item.suffix in {".sh", ".command"} or item.name.startswith("gemma-"):
                os.chmod(dst, stat.S_IMODE(dst.stat().st_mode) | 0o755)

    (node_dir / "OVERLAY_VERSION").write_text(f"{latest_ver}\n", encoding="utf-8")

# Restart node service if managed by OpenRC (Alpine) or systemd --user
if shutil.which("rc-service"):
    subprocess.run(["rc-service", "gemma-node", "restart"], check=False)
elif shutil.which("systemctl"):
    subprocess.run(["systemctl", "--user", "restart", "gemma-node"], check=False)

log(f"[Gemma Node] Overlay updated to v{latest_ver} (config preserved).")
PYEOF
