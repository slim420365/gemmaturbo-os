"""Gemma Studio v10.5.2 — Encrypted Multi-Device Account & Profile Sync.

Provides local-first, passphrase-encrypted profile vaulting so signing in on a
second device (Linux, macOS, Windows, or Android/Termux) automatically restores:
  - api_keys    : Cloud Gemini API key and configured provider keys
  - oauth_certs : Local OAuth client secrets / token JSON files (optional)
  - mesh_config : LAN mesh pairing token, known nodes, and local node settings
  - ui_prefs    : Preferred theme, default model, and UI preferences
  - setup_state : First-run Setup Wizard state & remote Ollama URL

Decrypted secrets are kept strictly in memory while unlocked and never written
in plaintext to any public folder or manifest.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import shutil
import socket
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

STUDIO_HOME = Path.home() / ".gemma-studio"
VAULT_PATH = STUDIO_HOME / "profile_vault.enc"
ACCOUNT_META_PATH = STUDIO_HOME / "profile_account.json"
DEFAULT_SYNC_DIR = Path.home() / "GemmaStudioSync"
DEFAULT_SYNC_FILE = DEFAULT_SYNC_DIR / "profile_vault.enc"

ALL_CATEGORIES = ("api_keys", "oauth_certs", "mesh_config", "ui_prefs", "setup_state", "controller_profile", "bench_config")
PAIR_TTL_SECONDS = 600  # 10 minutes
PBKDF2_ITERATIONS = 200_000

# In-memory only state (cleared on lock/unlink/shutdown)
_UNLOCKED_KEY: bytes | None = None
_PAIR_SESSIONS: dict[str, dict[str, Any]] = {}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _is_private_lan_ip(ip: str) -> bool:
    parts = ip.split(".")
    if len(parts) != 4:
        return False
    try:
        a, b = int(parts[0]), int(parts[1])
    except ValueError:
        return False
    if a == 10:
        return True
    if a == 172 and 16 <= b <= 31:
        return True
    if a == 192 and b == 168:
        return True
    return False


def _detect_lan_ip() -> str:
    candidates: list[str] = []
    for target in (("192.168.1.1", 80), ("10.5.2.1", 80), ("8.8.8.8", 80)):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.settimeout(0.25)
                s.connect(target)
                ip = str(s.getsockname()[0])
                if ip and not ip.startswith("127.") and ip not in candidates:
                    candidates.append(ip)
        except Exception:
            pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = str(info[4][0])
            if ip and not ip.startswith("127.") and ip not in candidates:
                candidates.append(ip)
    except Exception:
        pass
    for ip in candidates:
        if _is_private_lan_ip(ip):
            return ip
    return candidates[0] if candidates else "127.0.0.1"


def discover_lan_peers(port: int = 8420, timeout: float = 0.45) -> list[dict[str, Any]]:
    """Fast parallel scan of local /24 subnet for Gemma Studio peers on port 8420."""
    import concurrent.futures
    my_ip = _detect_lan_ip()
    if my_ip.startswith("127.") or my_ip.count(".") != 3:
        return []
    prefix = ".".join(my_ip.split(".")[:3])
    targets = [f"{prefix}.{i}" for i in range(1, 255) if f"{prefix}.{i}" != my_ip]

    def _probe(ip: str) -> dict[str, Any] | None:
        url = f"http://{ip}:{port}/api/health"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Gemma-Studio-Discovery/10.5.2"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8", errors="ignore") or "{}")
                    if isinstance(data, dict) and ("ok" in data or "status" in data or "version" in data):
                        return {
                            "ip": ip,
                            "host_url": f"http://{ip}:{port}",
                            "version": str(data.get("version") or ""),
                            "name": str(data.get("hostname") or data.get("device") or ip),
                        }
        except Exception:
            pass
        return None

    found: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=48) as ex:
        for res in ex.map(_probe, targets):
            if res is not None:
                found.append(res)
    found.sort(key=lambda d: [int(x) for x in d["ip"].split(".")])
    return found


def _derive_key(passphrase: str, salt: bytes) -> bytes:
    if not passphrase or len(passphrase) < 6:
        raise ValueError("Passphrase must be at least 6 characters.")
    return hashlib.pbkdf2_hmac(
        "sha256", passphrase.encode("utf-8"), salt, PBKDF2_ITERATIONS, dklen=32
    )


def _stream_xor(key: bytes, nonce: bytes, data: bytes) -> bytes:
    out = bytearray(len(data))
    block_idx = 0
    pos = 0
    while pos < len(data):
        block = hashlib.sha256(key + nonce + block_idx.to_bytes(4, "big")).digest()
        chunk_len = min(len(block), len(data) - pos)
        for i in range(chunk_len):
            out[pos + i] = data[pos + i] ^ block[i]
        pos += chunk_len
        block_idx += 1
    return bytes(out)


def encrypt_vault_payload(payload: dict[str, Any], passphrase: str) -> dict[str, Any]:
    """Encrypt a JSON-serializable profile payload using AES-256-GCM (or stdlib EtM fallback)."""
    salt = secrets.token_bytes(16)
    nonce = secrets.token_bytes(12)
    key = _derive_key(passphrase, salt)
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")

    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # type: ignore

        ct = AESGCM(key).encrypt(nonce, raw, None)
        envelope = {
            "schema": "gemma-profile-vault/1.0",
            "cipher": "aes-256-gcm",
            "iterations": PBKDF2_ITERATIONS,
            "salt": base64.b64encode(salt).decode("ascii"),
            "nonce": base64.b64encode(nonce).decode("ascii"),
            "ciphertext": base64.b64encode(ct).decode("ascii"),
            "updated_at": payload.get("updated_at") or _now_iso(),
            "account_label": str(payload.get("account_label") or ""),
            "categories": list(payload.get("data", {}).keys()),
        }
    except ImportError:
        enc_key = hashlib.sha256(key + b"enc").digest()
        mac_key = hashlib.sha256(key + b"mac").digest()
        ct = _stream_xor(enc_key, nonce, raw)
        tag = hmac.new(mac_key, salt + nonce + ct, hashlib.sha256).digest()
        envelope = {
            "schema": "gemma-profile-vault/1.0",
            "cipher": "hmac-sha256-ctr-v1",
            "iterations": PBKDF2_ITERATIONS,
            "salt": base64.b64encode(salt).decode("ascii"),
            "nonce": base64.b64encode(nonce).decode("ascii"),
            "ciphertext": base64.b64encode(ct).decode("ascii"),
            "mac": base64.b64encode(tag).decode("ascii"),
            "updated_at": payload.get("updated_at") or _now_iso(),
            "account_label": str(payload.get("account_label") or ""),
            "categories": list(payload.get("data", {}).keys()),
        }
    return envelope


def decrypt_vault_payload(envelope: dict[str, Any], passphrase: str) -> dict[str, Any]:
    """Decrypt and authenticate a profile vault envelope."""
    if not isinstance(envelope, dict) or envelope.get("schema") != "gemma-profile-vault/1.0":
        raise ValueError("Invalid or unsupported profile vault format.")
    salt = base64.b64decode(envelope["salt"])
    nonce = base64.b64decode(envelope["nonce"])
    ct = base64.b64decode(envelope["ciphertext"])
    iters = int(envelope.get("iterations") or PBKDF2_ITERATIONS)
    if not passphrase:
        raise ValueError("Passphrase is required to unlock this profile vault.")
    key = hashlib.pbkdf2_hmac("sha256", passphrase.encode("utf-8"), salt, iters, dklen=32)

    cipher = envelope.get("cipher")
    if cipher == "aes-256-gcm":
        try:
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # type: ignore

            raw = AESGCM(key).decrypt(nonce, ct, None)
        except Exception as exc:
            raise ValueError("Incorrect passphrase or corrupted vault.") from exc
    elif cipher == "hmac-sha256-ctr-v1":
        enc_key = hashlib.sha256(key + b"enc").digest()
        mac_key = hashlib.sha256(key + b"mac").digest()
        expected = base64.b64decode(envelope.get("mac") or "")
        actual = hmac.new(mac_key, salt + nonce + ct, hashlib.sha256).digest()
        if not hmac.compare_digest(expected, actual):
            raise ValueError("Incorrect passphrase or corrupted vault.")
        raw = _stream_xor(enc_key, nonce, ct)
    else:
        raise ValueError(f"Unsupported vault cipher: {cipher}")

    parsed = json.loads(raw.decode("utf-8"))
    if not isinstance(parsed, dict):
        raise ValueError("Decrypted vault payload is invalid.")
    return parsed


def load_account_meta() -> dict[str, Any]:
    if ACCOUNT_META_PATH.is_file():
        try:
            data = json.loads(ACCOUNT_META_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {
        "signed_in": False,
        "account_label": "",
        "sync_folder": str(DEFAULT_SYNC_DIR),
        "last_synced_at": "",
        "selected_categories": list(ALL_CATEGORIES),
        "device_name": socket.gethostname(),
    }


def save_account_meta(updates: dict[str, Any]) -> dict[str, Any]:
    cur = load_account_meta()
    cur.update(updates)
    ACCOUNT_META_PATH.parent.mkdir(parents=True, exist_ok=True)
    ACCOUNT_META_PATH.write_text(json.dumps(cur, indent=2) + "\n", encoding="utf-8")
    return cur


def _read_json_safe(path: Path) -> dict[str, Any]:
    if path.is_file():
        try:
            d = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return d
        except Exception:
            pass
    return {}


def _merge_mesh_nodes(
    existing: dict[str, Any] | None,
    incoming: dict[str, Any] | None,
    extra_peers: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Additively merge mesh configs so clusters scale cleanly to A, B, C, D... N devices."""
    base = dict(existing) if isinstance(existing, dict) else {}
    inc = dict(incoming) if isinstance(incoming, dict) else {}
    merged = {**base, **inc}
    nodes_by_key: dict[str, dict[str, Any]] = {}

    def _add(node: Any) -> None:
        if not isinstance(node, dict):
            return
        host = str(node.get("host") or node.get("ip") or "").strip()
        name = str(node.get("name") or node.get("hostname") or host).strip()
        if not host and not name:
            return
        key = host if host and not host.startswith("127.") else name.lower()
        if not key:
            return
        prev = nodes_by_key.get(key, {})
        nodes_by_key[key] = {**prev, **node, "host": host or prev.get("host", ""), "name": name or prev.get("name", "")}

    for src in (base.get("nodes"), inc.get("nodes"), extra_peers):
        if isinstance(src, list):
            for n in src:
                _add(n)

    merged["nodes"] = list(nodes_by_key.values())
    return merged


def collect_local_profile(
    categories: list[str] | None = None,
    gemini_key: str = "",
    cluster_config: dict[str, Any] | None = None,
    extra_ui_prefs: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Gather selected categories from local Gemma Studio configuration files."""
    chosen = [c for c in (categories or list(ALL_CATEGORIES)) if c in ALL_CATEGORIES]
    data: dict[str, Any] = {}

    if "api_keys" in chosen:
        advisor_cfg = _read_json_safe(STUDIO_HOME / "advisor_config.json")
        merged_keys = dict(advisor_cfg)
        key_val = (gemini_key or str(advisor_cfg.get("gemini_api_key") or "")).strip()
        if key_val:
            merged_keys["gemini_api_key"] = key_val
        data["api_keys"] = merged_keys

    if "oauth_certs" in chosen:
        oauth_files: dict[str, str] = {}
        for candidate in (
            STUDIO_HOME / "credentials.json",
            STUDIO_HOME / "token.json",
            STUDIO_HOME / "google_oauth_client.json",
            STUDIO_HOME / "google_oauth_token.json",
            STUDIO_HOME / "google_drive_token.json",
            STUDIO_HOME / "google_credentials.json",
            STUDIO_HOME / "google_token.json",
            STUDIO_HOME / "mail_accounts.json",
        ):
            if candidate.is_file():
                try:
                    oauth_files[candidate.name] = candidate.read_text(encoding="utf-8")
                except Exception:
                    pass
        data["oauth_certs"] = oauth_files

    if "mesh_config" in chosen:
        cluster = dict(cluster_config) if isinstance(cluster_config, dict) else (
            _read_json_safe(STUDIO_HOME / "cluster.json") or _read_json_safe(STUDIO_HOME / "cluster_config.json")
        )
        # Ensure this source device is always included so A, B, C, D... N grow additively
        self_ip = _detect_lan_ip()
        self_peer = {"name": socket.gethostname(), "host": self_ip, "studio_port": 8420, "enabled": True}
        cluster = _merge_mesh_nodes(cluster, {}, [self_peer])
        data["mesh_config"] = cluster

    if "ui_prefs" in chosen:
        prefs = _read_json_safe(STUDIO_HOME / "ui_prefs.json")
        if isinstance(extra_ui_prefs, dict):
            prefs.update(extra_ui_prefs)
        data["ui_prefs"] = prefs

    if "setup_state" in chosen:
        data["setup_state"] = _read_json_safe(STUDIO_HOME / "initial_setup.json")

    if "controller_profile" in chosen:
        ctrl_user = Path.home() / ".config/gemmaturbo/controller-profile.json"
        ctrl_sys = Path("/etc/gemmaturbo/controller-profile.json")
        ctrl_data = _read_json_safe(ctrl_user) or _read_json_safe(ctrl_sys)
        if ctrl_data:
            data["controller_profile"] = ctrl_data

    if "bench_config" in chosen:
        bench_cfg = (
            _read_json_safe(Path.home() / ".gemma-bench/config.json")
            or _read_json_safe(Path.home() / ".config/gemma-bench/config.json")
        )
        if bench_cfg:
            data["bench_config"] = bench_cfg

    return data


def apply_profile_data(
    data: dict[str, Any],
    categories: list[str] | None = None,
    set_gemini_key_cb: Any = None,
    save_cluster_cb: Any = None,
) -> dict[str, Any]:
    """Apply decrypted profile categories onto this device."""
    STUDIO_HOME.mkdir(parents=True, exist_ok=True)
    allowed = set(categories or list(ALL_CATEGORIES))
    applied: list[str] = []

    parity_summary: dict[str, Any] = {
        "api_keys_count": 0,
        "has_gemini_key": False,
        "oauth_files": [],
        "mesh_nodes_count": 0,
        "ui_prefs_count": 0,
        "local_storage_keys": 0,
        "setup_synced": False,
        "controller_synced": False,
        "bench_synced": False,
    }
    local_storage_out: dict[str, Any] = {}

    if "api_keys" in allowed and isinstance(data.get("api_keys"), dict) and data["api_keys"]:
        cfg_path = STUDIO_HOME / "advisor_config.json"
        cfg = _read_json_safe(cfg_path)
        for k, v in data["api_keys"].items():
            if v not in (None, ""):
                cfg[k] = v
                parity_summary["api_keys_count"] += 1
        gkey = str(cfg.get("gemini_api_key") or "").strip()
        if gkey:
            parity_summary["has_gemini_key"] = True
            if callable(set_gemini_key_cb):
                set_gemini_key_cb(gkey)
        cfg_path.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
        applied.append("api_keys")

    if "oauth_certs" in allowed and isinstance(data.get("oauth_certs"), dict):
        wrote: list[str] = []
        for fname, content in data["oauth_certs"].items():
            safe_name = Path(str(fname)).name
            if not safe_name.endswith(".json") or not isinstance(content, str):
                continue
            target = STUDIO_HOME / safe_name
            target.write_text(content, encoding="utf-8")
            try:
                os.chmod(target, 0o600)
            except Exception:
                pass
            wrote.append(safe_name)
        if wrote:
            parity_summary["oauth_files"] = wrote
            applied.append("oauth_certs")

    if "mesh_config" in allowed and isinstance(data.get("mesh_config"), dict) and data["mesh_config"]:
        existing_cluster = _read_json_safe(STUDIO_HOME / "cluster.json") or _read_json_safe(STUDIO_HOME / "cluster_config.json")
        self_peer = {"name": socket.gethostname(), "host": _detect_lan_ip(), "studio_port": 8420, "enabled": True}
        merged_cluster = _merge_mesh_nodes(existing_cluster, data["mesh_config"], [self_peer])
        if callable(save_cluster_cb):
            save_cluster_cb(merged_cluster)
        else:
            (STUDIO_HOME / "cluster.json").write_text(
                json.dumps(merged_cluster, indent=2) + "\n", encoding="utf-8"
            )
        parity_summary["mesh_nodes_count"] = len(merged_cluster.get("nodes") or [])
        applied.append("mesh_config")

    if "ui_prefs" in allowed and isinstance(data.get("ui_prefs"), dict) and data["ui_prefs"]:
        cur_prefs = _read_json_safe(STUDIO_HOME / "ui_prefs.json")
        cur_prefs.update(data["ui_prefs"])
        (STUDIO_HOME / "ui_prefs.json").write_text(
            json.dumps(cur_prefs, indent=2) + "\n", encoding="utf-8"
        )
        ls = data["ui_prefs"].get("local_storage")
        if isinstance(ls, dict):
            local_storage_out = ls
            parity_summary["local_storage_keys"] = len(ls)
        parity_summary["ui_prefs_count"] = len(data["ui_prefs"])
        applied.append("ui_prefs")

    if "setup_state" in allowed and isinstance(data.get("setup_state"), dict) and data["setup_state"]:
        (STUDIO_HOME / "initial_setup.json").write_text(
            json.dumps(data["setup_state"], indent=2) + "\n", encoding="utf-8"
        )
        parity_summary["setup_synced"] = True
        applied.append("setup_state")

    if "controller_profile" in allowed and isinstance(data.get("controller_profile"), dict) and data["controller_profile"]:
        ctrl_dir = Path.home() / ".config/gemmaturbo"
        ctrl_dir.mkdir(parents=True, exist_ok=True)
        (ctrl_dir / "controller-profile.json").write_text(
            json.dumps(data["controller_profile"], indent=2) + "\n", encoding="utf-8"
        )
        parity_summary["controller_synced"] = True
        applied.append("controller_profile")

    if "bench_config" in allowed and isinstance(data.get("bench_config"), dict) and data["bench_config"]:
        bench_dir = Path.home() / ".gemma-bench"
        bench_dir.mkdir(parents=True, exist_ok=True)
        bpath = bench_dir / "config.json"
        bcfg = _read_json_safe(bpath)
        bcfg.update(data["bench_config"])
        bpath.write_text(json.dumps(bcfg, indent=2) + "\n", encoding="utf-8")
        parity_summary["bench_synced"] = True
        applied.append("bench_config")

    # Keep Gemma Bench API key & mesh peers synonymous with Studio after any sync
    try:
        adv = _read_json_safe(STUDIO_HOME / "advisor_config.json")
        gkey_sync = str(adv.get("gemini_api_key") or "").strip()
        if gkey_sync:
            bench_dir = Path.home() / ".gemma-bench"
            bench_dir.mkdir(parents=True, exist_ok=True)
            bpath = bench_dir / "config.json"
            bcfg = _read_json_safe(bpath)
            if not bcfg.get("gemini_api_key"):
                bcfg["gemini_api_key"] = gkey_sync
                bpath.write_text(json.dumps(bcfg, indent=2) + "\n", encoding="utf-8")
                parity_summary["bench_synced"] = True
    except Exception:
        pass

    return {
        "applied_categories": applied,
        "applied_count": len(applied),
        "parity_summary": parity_summary,
        "local_storage": local_storage_out,
    }


def save_vault_to_disk(
    account_label: str,
    passphrase: str,
    categories: list[str] | None = None,
    sync_folder: str = "",
    gemini_key: str = "",
    cluster_config: dict[str, Any] | None = None,
    extra_ui_prefs: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Encrypt local settings into profile_vault.enc and mirror to optional sync folder."""
    global _UNLOCKED_KEY
    chosen = [c for c in (categories or list(ALL_CATEGORIES)) if c in ALL_CATEGORIES]
    now = _now_iso()
    profile_data = collect_local_profile(
        categories=chosen,
        gemini_key=gemini_key,
        cluster_config=cluster_config,
        extra_ui_prefs=extra_ui_prefs,
    )
    payload = {
        "account_label": account_label.strip(),
        "source_device": socket.gethostname(),
        "updated_at": now,
        "data": profile_data,
    }
    envelope = encrypt_vault_payload(payload, passphrase)
    text = json.dumps(envelope, indent=2) + "\n"

    VAULT_PATH.parent.mkdir(parents=True, exist_ok=True)
    VAULT_PATH.write_text(text, encoding="utf-8")
    try:
        os.chmod(VAULT_PATH, 0o600)
    except Exception:
        pass

    _UNLOCKED_KEY = _derive_key(passphrase, base64.b64decode(envelope["salt"]))

    mirrored_to = ""
    target_dir_str = (sync_folder or load_account_meta().get("sync_folder") or "").strip()
    if target_dir_str:
        try:
            target_dir = Path(target_dir_str).expanduser()
            target_dir.mkdir(parents=True, exist_ok=True)
            mirror_path = target_dir / "profile_vault.enc"
            mirror_path.write_text(text, encoding="utf-8")
            mirrored_to = str(mirror_path)
        except Exception:
            mirrored_to = ""

    meta = save_account_meta({
        "signed_in": True,
        "account_label": account_label.strip(),
        "sync_folder": target_dir_str,
        "last_synced_at": now,
        "selected_categories": chosen,
        "cipher": envelope["cipher"],
    })
    return {
        "ok": True,
        "vault_path": str(VAULT_PATH),
        "mirrored_to": mirrored_to,
        "cipher": envelope["cipher"],
        "categories": chosen,
        "updated_at": now,
        "account": meta,
    }


def _find_vault_source(source_path: str = "") -> Path | None:
    if source_path and Path(source_path).expanduser().is_file():
        return Path(source_path).expanduser()
    meta = load_account_meta()
    sync_dir = str(meta.get("sync_folder") or "").strip()
    if sync_dir:
        candidate = Path(sync_dir).expanduser() / "profile_vault.enc"
        if candidate.is_file():
            return candidate
    if VAULT_PATH.is_file():
        return VAULT_PATH
    return None


def pull_and_apply_vault(
    passphrase: str,
    categories: list[str] | None = None,
    source_path: str = "",
    envelope_override: dict[str, Any] | None = None,
    force: bool = False,
    set_gemini_key_cb: Any = None,
    save_cluster_cb: Any = None,
) -> dict[str, Any]:
    """Decrypt a profile vault and apply selected categories with conflict check."""
    global _UNLOCKED_KEY
    if envelope_override is not None:
        envelope = envelope_override
        used_source = "lan_peer"
    else:
        src = _find_vault_source(source_path)
        if src is None:
            return {"ok": False, "error": "No profile_vault.enc found locally or in your sync folder."}
        envelope = json.loads(src.read_text(encoding="utf-8"))
        used_source = str(src)

    meta = load_account_meta()
    local_ts = str(meta.get("last_synced_at") or "")
    remote_ts = str(envelope.get("updated_at") or "")
    if local_ts and remote_ts and local_ts > remote_ts and not force:
        return {
            "ok": False,
            "conflict": True,
            "local_updated_at": local_ts,
            "remote_updated_at": remote_ts,
            "account_label": envelope.get("account_label", ""),
            "error": "Your local profile is newer than the remote vault. Confirm to overwrite local settings.",
        }

    payload = decrypt_vault_payload(envelope, passphrase)
    _UNLOCKED_KEY = _derive_key(passphrase, base64.b64decode(envelope["salt"]))

    applied = apply_profile_data(
        payload.get("data") or {},
        categories=categories,
        set_gemini_key_cb=set_gemini_key_cb,
        save_cluster_cb=save_cluster_cb,
    )

    VAULT_PATH.parent.mkdir(parents=True, exist_ok=True)
    VAULT_PATH.write_text(json.dumps(envelope, indent=2) + "\n", encoding="utf-8")

    updated_meta = save_account_meta({
        "signed_in": True,
        "account_label": str(payload.get("account_label") or meta.get("account_label") or ""),
        "last_synced_at": remote_ts or _now_iso(),
        "selected_categories": list(categories or payload.get("data", {}).keys()),
    })
    return {
        "ok": True,
        "source": used_source,
        "source_device": payload.get("source_device", ""),
        "account_label": payload.get("account_label", ""),
        "updated_at": remote_ts,
        **applied,
        "account": updated_meta,
    }


def _prune_pair_sessions() -> None:
    now = time.time()
    expired = [k for k, v in _PAIR_SESSIONS.items() if v.get("expires_at", 0) < now]
    for k in expired:
        _PAIR_SESSIONS.pop(k, None)


def create_clone_session(
    passphrase: str,
    account_label: str = "",
    categories: list[str] | None = None,
    port: int = 8420,
    gemini_key: str = "",
    cluster_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate a temporary single-use 6-digit code to clone this device over LAN."""
    _prune_pair_sessions()
    chosen = [c for c in (categories or list(ALL_CATEGORIES)) if c in ALL_CATEGORIES]
    payload = {
        "account_label": account_label.strip() or load_account_meta().get("account_label", ""),
        "source_device": socket.gethostname(),
        "updated_at": _now_iso(),
        "data": collect_local_profile(
            categories=chosen, gemini_key=gemini_key, cluster_config=cluster_config, extra_ui_prefs=extra_ui_prefs
        ),
    }
    envelope = encrypt_vault_payload(payload, passphrase)
    code = f"{secrets.randbelow(1_000_000):06d}"
    expires_at = time.time() + PAIR_TTL_SECONDS
    _PAIR_SESSIONS[code] = {"envelope": envelope, "expires_at": expires_at}
    lan_ip = _detect_lan_ip()
    return {
        "ok": True,
        "code": code,
        "expires_in_seconds": PAIR_TTL_SECONDS,
        "host_url": f"http://{lan_ip}:{port}",
        "categories": chosen,
        "cipher": envelope["cipher"],
    }


def redeem_clone_session(code: str, consume: bool = False) -> dict[str, Any]:
    """Return encrypted vault envelope for a valid 6-digit code (keeps code alive until confirmed)."""
    _prune_pair_sessions()
    clean = str(code or "").strip()
    entry = _PAIR_SESSIONS.pop(clean, None) if consume else _PAIR_SESSIONS.get(clean)
    if entry is None:
        return {"ok": False, "error": "Invalid or expired pairing code. Generate a fresh 6-digit code on Computer A."}
    return {"ok": True, "envelope": entry["envelope"], "expires_at": entry.get("expires_at", 0)}


def confirm_clone_session(
    code: str,
    peer_info: dict[str, Any] | None = None,
    save_cluster_cb: Any = None,
) -> dict[str, Any]:
    """Expire a pairing code after apply succeeds AND register the joining device into our mesh."""
    _prune_pair_sessions()
    clean = str(code or "").strip()
    _PAIR_SESSIONS.pop(clean, None)
    added_peer = False
    mesh_nodes_count = 0
    if isinstance(peer_info, dict) and (peer_info.get("host") or peer_info.get("name")):
        existing = _read_json_safe(STUDIO_HOME / "cluster.json") or _read_json_safe(STUDIO_HOME / "cluster_config.json")
        self_peer = {"name": socket.gethostname(), "host": _detect_lan_ip(), "studio_port": 8420, "enabled": True}
        new_peer = {
            "name": str(peer_info.get("name") or peer_info.get("host") or "").strip(),
            "host": str(peer_info.get("host") or "").strip(),
            "studio_port": int(peer_info.get("studio_port") or 8420),
            "enabled": True,
        }
        merged = _merge_mesh_nodes(existing, {}, [self_peer, new_peer])
        if callable(save_cluster_cb):
            save_cluster_cb(merged)
        else:
            (STUDIO_HOME / "cluster.json").write_text(json.dumps(merged, indent=2) + "\n", encoding="utf-8")
        added_peer = True
        mesh_nodes_count = len(merged.get("nodes") or [])
    return {"ok": True, "peer_registered": added_peer, "mesh_nodes_count": mesh_nodes_count}


def clone_from_peer(
    peer_url: str,
    code: str,
    passphrase: str,
    categories: list[str] | None = None,
    force: bool = True,
    set_gemini_key_cb: Any = None,
    save_cluster_cb: Any = None,
) -> dict[str, Any]:
    """Pull an encrypted vault from another Gemma Studio device via 6-digit code."""
    base = str(peer_url or "").strip().rstrip("/")
    if not base.startswith("http"):
        base = f"http://{base}"
    # Fast pre-flight reachability check so users get a clear diagnosis instead of a generic error
    try:
        h_req = urllib.request.Request(f"{base}/api/health", headers={"User-Agent": "Gemma-Studio-Sync/10.5.2"})
        with urllib.request.urlopen(h_req, timeout=2.5) as h_resp:
            _ = h_resp.read(256)
    except Exception as exc:
        detail = str(exc).strip() or type(exc).__name__
        if "111" in detail or "refused" in detail.lower():
            return {"ok": False, "error": f"{base} refused connection — that device is likely still bound to 127.0.0.1 instead of 0.0.0.0. Open Tab 2 on that device and click Enable LAN Sharing."}
        if "timed out" in detail.lower() or isinstance(exc, TimeoutError):
            return {"ok": False, "error": f"{base} timed out — check that both devices are on the same Wi-Fi/LAN and that TCP port 8420 is open in the other device's firewall."}
        return {"ok": False, "error": f"Could not reach {base} ({detail}). Verify the IP address and that Gemma Studio is running there."}

    clean_code = str(code or "").strip()
    body = json.dumps({"code": clean_code}).encode("utf-8")
    req = urllib.request.Request(
        f"{base}/api/account/pair/fetch",
        data=body,
        headers={"Content-Type": "application/json", "User-Agent": "Gemma-Studio-Sync/10.5.2"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10.0) as resp:
            res = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return {"ok": False, "error": f"Peer returned HTTP {exc.code}"}
    except Exception as exc:
        detail = str(exc).strip() or type(exc).__name__
        return {"ok": False, "error": f"Connected to {base}, but pairing fetch failed ({detail})."}

    if not res.get("ok") or not isinstance(res.get("envelope"), dict):
        return {"ok": False, "error": res.get("error") or "Invalid pairing response from peer."}

    applied = pull_and_apply_vault(
        passphrase=passphrase,
        categories=categories,
        envelope_override=res["envelope"],
        force=force,
        set_gemini_key_cb=set_gemini_key_cb,
        save_cluster_cb=save_cluster_cb,
    )
    if applied.get("ok"):
        # Best-effort confirmation to expire the code now that apply succeeded
        try:
            c_req = urllib.request.Request(
                f"{base}/api/account/pair/confirm",
                data=json.dumps({"code": clean_code, "peer_info": {"name": socket.gethostname(), "host": _detect_lan_ip(), "studio_port": 8420}}).encode("utf-8"),
                headers={"Content-Type": "application/json", "User-Agent": "Gemma-Studio-Sync/10.5.2"},
                method="POST",
            )
            with urllib.request.urlopen(c_req, timeout=2.0):
                pass
        except Exception:
            pass
    return applied


def lock_session() -> dict[str, Any]:
    global _UNLOCKED_KEY
    _UNLOCKED_KEY = None
    return {"ok": True, "unlocked": False}


def unlink_device(wipe_local_secrets: bool = False) -> dict[str, Any]:
    """Sign out this device, lock memory key, and optionally wipe local decrypted secrets."""
    global _UNLOCKED_KEY
    _UNLOCKED_KEY = None
    _PAIR_SESSIONS.clear()

    wiped: list[str] = []
    if wipe_local_secrets:
        for fname in (
            "advisor_config.json",
            "credentials.json",
            "token.json",
            "google_oauth_client.json",
            "google_oauth_token.json",
            "google_drive_token.json",
            "google_credentials.json",
            "google_token.json",
            "mail_accounts.json",
        ):
            p = STUDIO_HOME / fname
            if p.is_file():
                try:
                    p.unlink()
                    wiped.append(fname)
                except Exception:
                    pass
    if ACCOUNT_META_PATH.is_file():
        try:
            ACCOUNT_META_PATH.unlink()
        except Exception:
            pass
    return {
        "ok": True,
        "signed_in": False,
        "unlocked": False,
        "wiped_files": wiped,
    }


def get_account_status() -> dict[str, Any]:
    _prune_pair_sessions()
    meta = load_account_meta()
    sync_dir = str(meta.get("sync_folder") or "").strip()
    sync_file_exists = bool(sync_dir and (Path(sync_dir).expanduser() / "profile_vault.enc").is_file())
    return {
        "ok": True,
        "signed_in": bool(meta.get("signed_in")),
        "unlocked": _UNLOCKED_KEY is not None,
        "account_label": str(meta.get("account_label") or ""),
        "device_name": socket.gethostname(),
        "lan_ip": _detect_lan_ip(),
        "vault_exists": VAULT_PATH.is_file(),
        "vault_path": str(VAULT_PATH),
        "sync_folder": sync_dir,
        "sync_vault_exists": sync_file_exists,
        "last_synced_at": str(meta.get("last_synced_at") or ""),
        "selected_categories": list(meta.get("selected_categories") or list(ALL_CATEGORIES)),
        "all_categories": list(ALL_CATEGORIES),
        "active_pair_codes": len(_PAIR_SESSIONS),
        "cipher_backend": _detect_cipher_backend(),
    }


def _detect_cipher_backend() -> str:
    try:
        import cryptography  # noqa: F401
        return "aes-256-gcm"
    except ImportError:
        return "hmac-sha256-ctr-v1"


def create_quick_clone_session(
    account_label: str = "",
    categories: list[str] | None = None,
    port: int = 8420,
    gemini_key: str = "",
    cluster_config: dict[str, Any] | None = None,
    extra_ui_prefs: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate a one-click 6-digit LAN clone code using the code itself as the transfer key."""
    _prune_pair_sessions()
    code = f"{secrets.randbelow(1_000_000):06d}"
    chosen = [c for c in (categories or list(ALL_CATEGORIES)) if c in ALL_CATEGORIES]
    payload = {
        "account_label": account_label.strip() or load_account_meta().get("account_label", ""),
        "source_device": socket.gethostname(),
        "updated_at": _now_iso(),
        "data": collect_local_profile(
            categories=chosen, gemini_key=gemini_key, cluster_config=cluster_config
        ),
    }
    envelope = encrypt_vault_payload(payload, code)
    expires_at = time.time() + PAIR_TTL_SECONDS
    _PAIR_SESSIONS[code] = {"envelope": envelope, "expires_at": expires_at}
    lan_ip = _detect_lan_ip()
    return {
        "ok": True,
        "code": code,
        "expires_in_seconds": PAIR_TTL_SECONDS,
        "host_url": f"http://{lan_ip}:{port}",
        "categories": chosen,
        "cipher": envelope["cipher"],
        "quick": True,
    }
