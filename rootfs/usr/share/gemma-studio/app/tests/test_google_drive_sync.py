"""Unit tests for Gemma Studio v9.5.0 Google Drive Vault Sync & Quick Pair."""
import json
import sys
import tempfile
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from app.backend import google_drive_sync as gds  # noqa: E402
from app.backend import profile_sync as ps  # noqa: E402


def test_derive_google_vault_passphrase():
    p1 = gds._derive_google_vault_passphrase("10987654321")
    p2 = gds._derive_google_vault_passphrase("10987654321")
    p3 = gds._derive_google_vault_passphrase("99999999999")
    assert p1 == p2
    assert p1 != p3
    assert len(p1) >= 20


def test_google_client_config_save_and_load():
    with tempfile.TemporaryDirectory() as tmp:
        orig_home = gds.STUDIO_HOME
        orig_cands = gds.GOOGLE_CLIENT_CANDIDATES
        try:
            tpath = Path(tmp)
            gds.STUDIO_HOME = tpath
            gds.GOOGLE_CLIENT_CANDIDATES = (tpath / "google_oauth_client.json", tpath / "credentials.json")
            bad = gds.save_client_config('{"foo":"bar"}')
            assert not bad["ok"]
            good = gds.save_client_config(json.dumps({
                "installed": {"client_id": "test-client-123.apps.googleusercontent.com", "client_secret": "sec-xyz"}
            }))
            assert good["ok"]
            loaded = gds.load_client_config()
            assert loaded is not None
            assert loaded["client_id"] == "test-client-123.apps.googleusercontent.com"
        finally:
            gds.STUDIO_HOME = orig_home
            gds.GOOGLE_CLIENT_CANDIDATES = orig_cands


def test_google_status_and_signout():
    with tempfile.TemporaryDirectory() as tmp:
        orig_tok = gds.GOOGLE_TOKEN_PATH
        orig_home = gds.STUDIO_HOME
        orig_cands = gds.GOOGLE_CLIENT_CANDIDATES
        try:
            tpath = Path(tmp)
            gds.STUDIO_HOME = tpath
            gds.GOOGLE_TOKEN_PATH = tpath / "google_drive_token.json"
            gds.GOOGLE_CLIENT_CANDIDATES = (tpath / "google_oauth_client.json",)
            st = gds.get_google_status()
            assert st["ok"] and not st["signed_in"] and not st["client_configured"]
            gds.GOOGLE_TOKEN_PATH.write_text(json.dumps({
                "sub": "12345", "email": "test@gmail.com", "access_token": "tok_abc"
            }), encoding="utf-8")
            st2 = gds.get_google_status()
            assert st2["signed_in"] and st2["email"] == "test@gmail.com"
            out = gds.sign_out_google()
            assert out["ok"] and not out["signed_in"]
            assert not gds.GOOGLE_TOKEN_PATH.exists()
        finally:
            gds.GOOGLE_TOKEN_PATH = orig_tok
            gds.STUDIO_HOME = orig_home
            gds.GOOGLE_CLIENT_CANDIDATES = orig_cands


def test_quick_clone_session_round_trip():
    ps._PAIR_SESSIONS.clear()
    res = ps.create_quick_clone_session(
        account_label="test@gmail.com",
        gemini_key="AIzaTestKey12345",
        cluster_config={"saved_nodes": []},
    )
    assert res["ok"] and res["quick"] and len(res["code"]) == 6
    fetched = ps.redeem_clone_session(res["code"])
    assert fetched["ok"]
    decrypted = ps.decrypt_vault_payload(fetched["envelope"], res["code"])
    assert decrypted["data"]["api_keys"]["gemini_api_key"] == "AIzaTestKey12345"
    # Single-use check
    assert not ps.redeem_clone_session(res["code"])["ok"]


if __name__ == "__main__":
    for fn in (
        test_derive_google_vault_passphrase,
        test_google_client_config_save_and_load,
        test_google_status_and_signout,
        test_quick_clone_session_round_trip,
    ):
        fn()
        print(f"  [PASS] {fn.__name__}")
