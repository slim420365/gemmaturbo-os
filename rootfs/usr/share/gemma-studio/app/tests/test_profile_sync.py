"""Lightweight pytest suite for app/backend/profile_sync.py."""
from __future__ import annotations

import json
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1] / "app"
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from backend import profile_sync as ps  # noqa: E402


def test_encrypt_decrypt_roundtrip():
    payload = {
        "account_label": "user@example.com",
        "updated_at": "2026-12-23T00:00:00+00:00",
        "data": {
            "api_keys": {"gemini_api_key": "AIzaTestKey123"},
            "mesh_config": {"pairing_token": "tok_abc"},
        },
    }
    env = ps.encrypt_vault_payload(payload, "super-secret-pass")
    assert env["schema"] == "gemma-profile-vault/1.0"
    assert "AIzaTestKey123" not in json.dumps(env)

    dec = ps.decrypt_vault_payload(env, "super-secret-pass")
    assert dec["data"]["api_keys"]["gemini_api_key"] == "AIzaTestKey123"
    assert dec["data"]["mesh_config"]["pairing_token"] == "tok_abc"


def test_decrypt_wrong_passphrase_rejected():
    env = ps.encrypt_vault_payload({"data": {"api_keys": {"gemini_api_key": "secret"}}}, "correct-horse")
    try:
        ps.decrypt_vault_payload(env, "wrong-battery")
        assert False, "Expected ValueError on wrong passphrase"
    except ValueError:
        pass


def test_save_pull_and_selective_categories(tmp_path, monkeypatch):
    home = tmp_path / ".gemma-studio"
    sync_dir = tmp_path / "sync"
    monkeypatch.setattr(ps, "STUDIO_HOME", home)
    monkeypatch.setattr(ps, "VAULT_PATH", home / "profile_vault.enc")
    monkeypatch.setattr(ps, "ACCOUNT_META_PATH", home / "profile_account.json")

    saved = ps.save_vault_to_disk(
        account_label="test@example.com",
        passphrase="my-strong-password",
        categories=["api_keys", "mesh_config"],
        sync_folder=str(sync_dir),
        gemini_key="AIzaSyncTest",
        cluster_config={"pairing_token": "mesh-999"},
    )
    assert saved["ok"] is True
    assert (sync_dir / "profile_vault.enc").is_file()

    # Pull only api_keys on clean home
    home2 = tmp_path / ".gemma-studio-2"
    monkeypatch.setattr(ps, "STUDIO_HOME", home2)
    monkeypatch.setattr(ps, "VAULT_PATH", home2 / "profile_vault.enc")
    monkeypatch.setattr(ps, "ACCOUNT_META_PATH", home2 / "profile_account.json")

    pulled = ps.pull_and_apply_vault(
        passphrase="my-strong-password",
        categories=["api_keys"],
        source_path=str(sync_dir / "profile_vault.enc"),
    )
    assert pulled["ok"] is True
    assert pulled["applied_categories"] == ["api_keys"]
    assert not (home2 / "cluster.json").is_file()
    assert json.loads((home2 / "advisor_config.json").read_text())["gemini_api_key"] == "AIzaSyncTest"


def test_conflict_detection(tmp_path, monkeypatch):
    home = tmp_path / ".gemma-studio"
    monkeypatch.setattr(ps, "STUDIO_HOME", home)
    monkeypatch.setattr(ps, "VAULT_PATH", home / "profile_vault.enc")
    monkeypatch.setattr(ps, "ACCOUNT_META_PATH", home / "profile_account.json")

    older_env = ps.encrypt_vault_payload(
        {"account_label": "a@b.com", "updated_at": "2026-01-01T00:00:00+00:00", "data": {}},
        "pass-1234",
    )
    ps.save_account_meta({"signed_in": True, "last_synced_at": "2026-12-23T00:00:00+00:00"})

    res = ps.pull_and_apply_vault(passphrase="pass-1234", envelope_override=older_env, force=False)
    assert res["ok"] is False
    assert res["conflict"] is True

    res_force = ps.pull_and_apply_vault(passphrase="pass-1234", envelope_override=older_env, force=True)
    assert res_force["ok"] is True


def test_six_digit_clone_session_single_use(tmp_path, monkeypatch):
    home = tmp_path / ".gemma-studio"
    monkeypatch.setattr(ps, "STUDIO_HOME", home)
    monkeypatch.setattr(ps, "VAULT_PATH", home / "profile_vault.enc")
    monkeypatch.setattr(ps, "ACCOUNT_META_PATH", home / "profile_account.json")

    created = ps.create_clone_session(
        passphrase="pair-pass-99",
        account_label="me@local",
        categories=["api_keys"],
        gemini_key="AIzaCloneKey",
    )
    assert created["ok"] is True
    assert len(created["code"]) == 6 and created["code"].isdigit()

    first = ps.redeem_clone_session(created["code"])
    assert first["ok"] is True
    second = ps.redeem_clone_session(created["code"])
    assert second["ok"] is False


def test_lock_and_unlink(tmp_path, monkeypatch):
    home = tmp_path / ".gemma-studio"
    home.mkdir(parents=True, exist_ok=True)
    (home / "advisor_config.json").write_text('{"gemini_api_key":"abc"}', encoding="utf-8")
    monkeypatch.setattr(ps, "STUDIO_HOME", home)
    monkeypatch.setattr(ps, "VAULT_PATH", home / "profile_vault.enc")
    monkeypatch.setattr(ps, "ACCOUNT_META_PATH", home / "profile_account.json")

    ps.save_account_meta({"signed_in": True, "account_label": "me@local"})
    locked = ps.lock_session()
    assert locked["unlocked"] is False

    unlinked = ps.unlink_device(wipe_local_secrets=True)
    assert unlinked["signed_in"] is False
    assert "advisor_config.json" in unlinked["wiped_files"]
    assert not (home / "advisor_config.json").is_file()
