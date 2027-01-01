"""Gemma Studio v10.5.2 — One-Click Sign in with Google & Automatic Drive Vault Sync.

Uses Google OAuth 2.0 Desktop/Installed loopback flow (`http://127.0.0.1:<port>/callback`)
with stdlib only (no extra Python packages required) and stores the user's encrypted
profile vault inside *their own* Google Drive hidden `appDataFolder`.

Privacy & security:
  - Zero creator credentials or tokens are ever bundled or touched.
  - Each user supplies their own Google OAuth Desktop `credentials.json` once
    (or uses an existing one in `~/.gemma-studio/credentials.json` / `google_oauth_client.json`).
  - One-click mode derives an account-bound AES-256-GCM / EtM vault key from the
    authenticated Google account's immutable `sub` ID + a per-vault random salt,
    so signing in on a second computer restores and autofills everything with zero
    extra passphrase required.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

from . import profile_sync

STUDIO_HOME = Path.home() / ".gemma-studio"
GOOGLE_TOKEN_PATH = STUDIO_HOME / "google_drive_token.json"
GOOGLE_CLIENT_CANDIDATES = (
    STUDIO_HOME / "google_oauth_client.json",
    STUDIO_HOME / "credentials.json",
)
GOOGLE_DRIVE_VAULT_NAME = "gemma_studio_profile_vault.json"
GOOGLE_SCOPES = "openid email profile https://www.googleapis.com/auth/drive.appdata"
GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_ENDPOINT = "https://openidconnect.googleapis.com/v1/userinfo"
GOOGLE_DRIVE_FILES_URL = "https://www.googleapis.com/drive/v3/files"
GOOGLE_DRIVE_UPLOAD_URL = "https://www.googleapis.com/upload/drive/v3/files"

_OAUTH_STATE: dict[str, Any] = {
    "in_progress": False,
    "last_error": "",
    "last_completed_at": "",
}
_OAUTH_LOCK = threading.Lock()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _derive_google_vault_passphrase(google_sub: str) -> str:
    """Derive a deterministic, strong per-account vault passphrase from Google `sub`."""
    if not google_sub or not str(google_sub).strip():
        raise ValueError("Missing Google account identifier (sub).")
    digest = hashlib.sha256(f"gemma-studio-gdrive-v1:{google_sub.strip()}".encode("utf-8")).hexdigest()
    return f"gsg_{digest[:40]}"


def find_client_config_path() -> Path | None:
    for p in GOOGLE_CLIENT_CANDIDATES:
        if p.is_file():
            return p
    return None


def load_client_config() -> dict[str, str] | None:
    path = find_client_config_path()
    if path is None:
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    section = raw.get("installed") or raw.get("web") or raw
    if not isinstance(section, dict):
        return None
    client_id = str(section.get("client_id") or "").strip()
    client_secret = str(section.get("client_secret") or "").strip()
    if not client_id:
        return None
    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "source_path": str(path),
    }


def save_client_config(raw_json_or_dict: Any) -> dict[str, Any]:
    """Validate and save the user's own Google OAuth Desktop credentials JSON."""
    if isinstance(raw_json_or_dict, str):
        try:
            data = json.loads(raw_json_or_dict)
        except json.JSONDecodeError as exc:
            return {"ok": False, "error": f"Invalid JSON: {exc}"}
    elif isinstance(raw_json_or_dict, dict):
        data = raw_json_or_dict
    else:
        return {"ok": False, "error": "Provide a Google OAuth credentials JSON object."}

    if "web" in data and "installed" not in data:
        return {"ok": False, "error": "That file is a 'Web application' OAuth client, which Google blocks for desktop loopback sign-in. In Google Cloud → Clients → + Create client, pick 'Desktop app', download that JSON, and upload it here."}
    section = data.get("installed") or data
    if not isinstance(section, dict) or not str(section.get("client_id") or "").strip():
        return {"ok": False, "error": "Missing `client_id` in Google OAuth credentials JSON."}

    STUDIO_HOME.mkdir(parents=True, exist_ok=True)
    target = STUDIO_HOME / "google_oauth_client.json"
    if "installed" in data or "web" in data:
        payload = data
    else:
        payload = {
            "installed": {
                "client_id": str(section.get("client_id")).strip(),
                "client_secret": str(section.get("client_secret") or "").strip(),
                "auth_uri": GOOGLE_AUTH_ENDPOINT,
                "token_uri": GOOGLE_TOKEN_ENDPOINT,
                "redirect_uris": ["http://127.0.0.1"],
            }
        }
    target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(target, 0o600)
    except Exception:
        pass
    return {"ok": True, "saved_to": str(target), "client_id_hint": str(section.get("client_id"))[:16] + "…"}


def load_google_token() -> dict[str, Any]:
    if GOOGLE_TOKEN_PATH.is_file():
        try:
            data = json.loads(GOOGLE_TOKEN_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def _save_google_token(data: dict[str, Any]) -> None:
    STUDIO_HOME.mkdir(parents=True, exist_ok=True)
    GOOGLE_TOKEN_PATH.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(GOOGLE_TOKEN_PATH, 0o600)
    except Exception:
        pass


def _http_json(url: str, *, method: str = "GET", headers: dict[str, str] | None = None, body: bytes | None = None, timeout: float = 15.0) -> dict[str, Any]:
    req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        text = resp.read().decode("utf-8")
        return json.loads(text) if text.strip() else {}


def _exchange_code_for_tokens(client_cfg: dict[str, str], code: str, redirect_uri: str, code_verifier: str) -> dict[str, Any]:
    form = {
        "client_id": client_cfg["client_id"],
        "code": code,
        "code_verifier": code_verifier,
        "grant_type": "authorization_code",
        "redirect_uri": redirect_uri,
    }
    if client_cfg.get("client_secret"):
        form["client_secret"] = client_cfg["client_secret"]
    encoded = urllib.parse.urlencode(form).encode("utf-8")
    return _http_json(
        GOOGLE_TOKEN_ENDPOINT,
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        body=encoded,
    )


def refresh_access_token_if_needed() -> str:
    """Return a valid Google OAuth access token, refreshing automatically if expired."""
    tok = load_google_token()
    access = str(tok.get("access_token") or "")
    expires_at = float(tok.get("expires_at") or 0)
    if access and time.time() < expires_at - 60:
        return access

    refresh = str(tok.get("refresh_token") or "")
    client_cfg = load_client_config()
    if not refresh or not client_cfg:
        raise ValueError("Not signed in with Google (or OAuth client credentials missing).")

    form = {
        "client_id": client_cfg["client_id"],
        "grant_type": "refresh_token",
        "refresh_token": refresh,
    }
    if client_cfg.get("client_secret"):
        form["client_secret"] = client_cfg["client_secret"]
    res = _http_json(
        GOOGLE_TOKEN_ENDPOINT,
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        body=urllib.parse.urlencode(form).encode("utf-8"),
    )
    new_access = str(res.get("access_token") or "")
    if not new_access:
        raise ValueError("Failed to refresh Google access token.")
    tok["access_token"] = new_access
    tok["expires_at"] = time.time() + int(res.get("expires_in") or 3600)
    _save_google_token(tok)
    return new_access


def _fetch_google_userinfo(access_token: str) -> dict[str, Any]:
    return _http_json(
        GOOGLE_USERINFO_ENDPOINT,
        headers={"Authorization": f"Bearer {access_token}"},
    )


def _find_drive_vault_file_id(access_token: str) -> str | None:
    params = urllib.parse.urlencode({
        "spaces": "appDataFolder",
        "q": f"name='{GOOGLE_DRIVE_VAULT_NAME}' and trashed=false",
        "fields": "files(id,name,modifiedTime)",
        "pageSize": 5,
    })
    res = _http_json(
        f"{GOOGLE_DRIVE_FILES_URL}?{params}",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    files = res.get("files") or []
    if files and isinstance(files[0], dict) and files[0].get("id"):
        return str(files[0]["id"])
    return None


def push_vault_to_google_drive(
    *,
    gemini_key: str = "",
    cluster_config: dict[str, Any] | None = None,
    categories: list[str] | None = None,
) -> dict[str, Any]:
    """Encrypt local settings with account-bound key and upload to Google Drive appDataFolder."""
    tok = load_google_token()
    sub = str(tok.get("sub") or "")
    email = str(tok.get("email") or "")
    if not sub:
        return {"ok": False, "error": "Sign in with Google first."}
    access_token = refresh_access_token_if_needed()
    passphrase = _derive_google_vault_passphrase(sub)

    chosen = [c for c in (categories or list(profile_sync.ALL_CATEGORIES)) if c in profile_sync.ALL_CATEGORIES]
    now = _now_iso()
    payload = {
        "account_label": email or sub,
        "google_sub": sub,
        "source_device": socket.gethostname(),
        "updated_at": now,
        "data": profile_sync.collect_local_profile(
            categories=chosen, gemini_key=gemini_key, cluster_config=cluster_config
        ),
    }
    envelope = profile_sync.encrypt_vault_payload(payload, passphrase)
    content_bytes = (json.dumps(envelope, indent=2) + "\n").encode("utf-8")

    existing_id = _find_drive_vault_file_id(access_token)
    if existing_id:
        upload_url = f"{GOOGLE_DRIVE_UPLOAD_URL}/{existing_id}?uploadType=media"
        method = "PATCH"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }
        body = content_bytes
    else:
        boundary = f"gs_{secrets.token_hex(12)}"
        meta = json.dumps({"name": GOOGLE_DRIVE_VAULT_NAME, "parents": ["appDataFolder"]}).encode("utf-8")
        body = (
            f"--{boundary}\r\n"
            f"Content-Type: application/json; charset=UTF-8\r\n\r\n"
        ).encode("utf-8") + meta + (
            f"\r\n--{boundary}\r\n"
            f"Content-Type: application/json\r\n\r\n"
        ).encode("utf-8") + content_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")
        upload_url = f"{GOOGLE_DRIVE_UPLOAD_URL}?uploadType=multipart"
        method = "POST"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": f"multipart/related; boundary={boundary}",
        }

    res = _http_json(upload_url, method=method, headers=headers, body=body)
    profile_sync.VAULT_PATH.parent.mkdir(parents=True, exist_ok=True)
    profile_sync.VAULT_PATH.write_bytes(content_bytes)
    profile_sync.save_account_meta({
        "signed_in": True,
        "provider": "google",
        "account_label": email or sub,
        "google_email": email,
        "last_synced_at": now,
        "selected_categories": chosen,
        "cipher": envelope["cipher"],
        "drive_file_id": str(res.get("id") or existing_id or ""),
    })
    return {
        "ok": True,
        "email": email,
        "drive_file_id": str(res.get("id") or existing_id or ""),
        "cipher": envelope["cipher"],
        "updated_at": now,
        "categories": chosen,
    }


def pull_vault_from_google_drive(
    *,
    categories: list[str] | None = None,
    set_gemini_key_cb: Any = None,
    save_cluster_cb: Any = None,
) -> dict[str, Any]:
    """Download and autofill the encrypted vault from Google Drive appDataFolder."""
    tok = load_google_token()
    sub = str(tok.get("sub") or "")
    if not sub:
        return {"ok": False, "error": "Sign in with Google first."}
    access_token = refresh_access_token_if_needed()
    file_id = _find_drive_vault_file_id(access_token)
    if not file_id:
        return {"ok": True, "empty": True, "applied_count": 0, "message": "No existing Google Drive vault yet — click Sync Now to create one."}

    req = urllib.request.Request(
        f"{GOOGLE_DRIVE_FILES_URL}/{file_id}?alt=media",
        headers={"Authorization": f"Bearer {access_token}"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=15.0) as resp:
        envelope = json.loads(resp.read().decode("utf-8"))

    passphrase = _derive_google_vault_passphrase(sub)
    return profile_sync.pull_and_apply_vault(
        passphrase=passphrase,
        categories=categories,
        envelope_override=envelope,
        force=True,
        set_gemini_key_cb=set_gemini_key_cb,
        save_cluster_cb=save_cluster_cb,
    )


def _pkce_pair() -> tuple[str, str]:
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode("ascii")
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
    return verifier, challenge


def start_google_oauth_flow(
    *,
    open_browser: bool = True,
    gemini_key_cb: Any = None,
    cluster_cb: Any = None,
    set_gemini_key_cb: Any = None,
    save_cluster_cb: Any = None,
) -> dict[str, Any]:
    """Start Google OAuth 2.0 loopback flow and auto-sync/pull from Drive on success."""
    client_cfg = load_client_config()
    if client_cfg is None:
        return {
            "ok": False,
            "needs_client_config": True,
            "error": "Upload or paste your Google OAuth Desktop credentials JSON once to enable one-click Sign in with Google.",
        }

    with _OAUTH_LOCK:
        if _OAUTH_STATE["in_progress"]:
            return {"ok": False, "error": "Google sign-in is already open in your browser. Finish or wait a moment."}
        _OAUTH_STATE["in_progress"] = True
        _OAUTH_STATE["last_error"] = ""

    verifier, challenge = _pkce_pair()
    state_nonce = secrets.token_urlsafe(16)
    result_box: dict[str, str] = {}
    done_ev = threading.Event()

    class _CallbackHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            if qs.get("state", [""])[0] != state_nonce:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(b"Invalid OAuth state.")
                return
            if "error" in qs:
                result_box["error"] = qs["error"][0]
            elif "code" in qs:
                result_box["code"] = qs["code"][0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            msg = (
                "<h2>Signed in to Gemma Studio!</h2><p>Your Google Drive Vault Sync is active. You can close this tab.</p>"
                if "code" in result_box
                else "<h2>Sign-in cancelled or failed.</h2><p>Return to Gemma Studio for details.</p>"
            )
            self.wfile.write(f"<html><body style='font-family:sans-serif;background:#0f1b2e;color:#eef3fb;padding:40px;text-align:center'>{msg}</body></html>".encode("utf-8"))
            done_ev.set()

    server = HTTPServer(("127.0.0.1", 0), _CallbackHandler)
    port = server.server_address[1]
    redirect_uri = f"http://127.0.0.1:{port}/callback"
    params = urllib.parse.urlencode({
        "client_id": client_cfg["client_id"],
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": GOOGLE_SCOPES,
        "access_type": "offline",
        "prompt": "consent",
        "state": state_nonce,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    })
    auth_url = f"{GOOGLE_AUTH_ENDPOINT}?{params}"

    def _worker() -> None:
        try:
            server.timeout = 180
            while not done_ev.is_set():
                server.handle_request()
            if "error" in result_box:
                _OAUTH_STATE["last_error"] = f"Google sign-in error: {result_box['error']}"
                return
            code = result_box.get("code")
            if not code:
                _OAUTH_STATE["last_error"] = "Timed out waiting for Google sign-in."
                return
            tok = _exchange_code_for_tokens(client_cfg, code, redirect_uri, verifier)
            access = str(tok.get("access_token") or "")
            info = _fetch_google_userinfo(access)
            saved = {
                "access_token": access,
                "refresh_token": str(tok.get("refresh_token") or ""),
                "expires_at": time.time() + int(tok.get("expires_in") or 3600),
                "email": str(info.get("email") or ""),
                "name": str(info.get("name") or ""),
                "sub": str(info.get("sub") or ""),
                "picture": str(info.get("picture") or ""),
                "signed_in_at": _now_iso(),
            }
            _save_google_token(saved)
            profile_sync.save_account_meta({
                "signed_in": True,
                "provider": "google",
                "account_label": saved["email"] or saved["name"] or "Google Account",
                "google_email": saved["email"],
            })
            # Auto-pull existing Drive vault; if none exists, push local settings to seed it.
            pulled = pull_vault_from_google_drive(
                set_gemini_key_cb=set_gemini_key_cb,
                save_cluster_cb=save_cluster_cb,
            )
            if pulled.get("empty"):
                gkey = gemini_key_cb() if callable(gemini_key_cb) else ""
                ccfg = cluster_cb() if callable(cluster_cb) else None
                push_vault_to_google_drive(gemini_key=str(gkey or ""), cluster_config=ccfg)
            _OAUTH_STATE["last_completed_at"] = _now_iso()
        except Exception as exc:
            _OAUTH_STATE["last_error"] = str(exc)
        finally:
            try:
                server.server_close()
            except Exception:
                pass
            with _OAUTH_LOCK:
                _OAUTH_STATE["in_progress"] = False

    threading.Thread(target=_worker, daemon=True, name="gemma-google-oauth").start()
    if open_browser:
        import shutil as _shutil, subprocess as _sp, sys as _sys
        launched = False
        if _sys.platform.startswith("linux") and _shutil.which("xdg-open"):
            try:
                _sp.Popen(["xdg-open", auth_url], stdout=_sp.DEVNULL, stderr=_sp.DEVNULL, start_new_session=True)
                launched = True
            except Exception:
                pass
        elif _sys.platform == "darwin" and _shutil.which("open"):
            try:
                _sp.Popen(["open", auth_url], stdout=_sp.DEVNULL, stderr=_sp.DEVNULL)
                launched = True
            except Exception:
                pass
        if not launched:
            try:
                webbrowser.open(auth_url, new=2)
            except Exception:
                pass
    return {"ok": True, "auth_url": auth_url, "redirect_uri": redirect_uri, "in_progress": True}


def sign_out_google() -> dict[str, Any]:
    if GOOGLE_TOKEN_PATH.is_file():
        try:
            GOOGLE_TOKEN_PATH.unlink()
        except Exception:
            pass
    meta = profile_sync.load_account_meta()
    if meta.get("provider") == "google":
        profile_sync.save_account_meta({"signed_in": False, "provider": "", "google_email": ""})
    _OAUTH_STATE["last_error"] = ""
    return {"ok": True, "signed_in": False}


def get_google_status() -> dict[str, Any]:
    tok = load_google_token()
    cfg = load_client_config()
    meta = profile_sync.load_account_meta()
    signed_in = bool(tok.get("sub") and (tok.get("access_token") or tok.get("refresh_token")))
    return {
        "ok": True,
        "client_configured": cfg is not None,
        "client_source": cfg.get("source_path", "") if cfg else "",
        "signed_in": signed_in,
        "email": str(tok.get("email") or ""),
        "name": str(tok.get("name") or ""),
        "last_synced_at": str(meta.get("last_synced_at") or ""),
        "drive_file_id": str(meta.get("drive_file_id") or ""),
        "in_progress": bool(_OAUTH_STATE["in_progress"]),
        "last_error": str(_OAUTH_STATE["last_error"]),
        "cipher_backend": profile_sync._detect_cipher_backend(),
    }
