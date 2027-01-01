"""Hidden / Opt-In Experimental External Model Providers & Custom BYO Instance Stage.

OFF by default. When disabled, Gemma Studio operates 100% pure Gemma & Gemini with zero changes.
When explicitly enabled by an advanced user in Hidden Developer Settings, allows polling:
  - Anthropic (Claude) via Messages API
  - OpenAI via Chat Completions API
  - Custom BYO Instances (any OpenAI-compatible, Ollama, or Anthropic-compatible endpoint)

Zero external dependencies (100% Python 3 Standard Library). API keys are stored owner-only
(0600) in $GEMMA_DATA_DIR/external_providers.json and always masked in API responses & logs.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any

from gemma_core import debug_logger as _dbg


def _store_path() -> Path:
    data_dir = os.environ.get("GEMMA_DATA_DIR", "").strip()
    base = Path(data_dir).expanduser() if data_dir else (Path.home() / ".local" / "share" / "gemma-studio")
    base.mkdir(parents=True, exist_ok=True)
    return base / "external_providers.json"


def _default_config() -> dict[str, Any]:
    return {
        "enabled": False,
        "providers": {
            "anthropic": {
                "id": "anthropic",
                "label": "Anthropic (Claude)",
                "api_format": "anthropic",
                "base_url": "https://api.anthropic.com",
                "model_id": "claude-sonnet-4-20250514",
                "api_key": "",
            },
            "openai": {
                "id": "openai",
                "label": "OpenAI",
                "api_format": "openai-compatible",
                "base_url": "https://api.openai.com/v1",
                "model_id": "gpt-4o",
                "api_key": "",
            },
        },
        "custom_instances": [],
    }


def _load_raw() -> dict[str, Any]:
    p = _store_path()
    cfg = _default_config()
    if not p.is_file():
        return cfg
    try:
        saved = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(saved, dict):
            cfg["enabled"] = bool(saved.get("enabled", False))
            if isinstance(saved.get("providers"), dict):
                for k in ("anthropic", "openai"):
                    if isinstance(saved["providers"].get(k), dict):
                        cfg["providers"][k].update(saved["providers"][k])
            if isinstance(saved.get("custom_instances"), list):
                cfg["custom_instances"] = [x for x in saved["custom_instances"] if isinstance(x, dict)]
    except Exception as exc:
        _dbg.log_exception(exc, category="external_providers_load", component="gemma-studio")
    return cfg


def _save_raw(cfg: dict[str, Any]) -> None:
    p = _store_path()
    p.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(p, 0o600)
    except Exception:
        pass


def _mask_entry(entry: dict[str, Any]) -> dict[str, Any]:
    out = dict(entry)
    key = str(out.pop("api_key", "") or "")
    out["has_api_key"] = bool(key)
    out["api_key_preview"] = (key[:6] + "..." + key[-4:]) if len(key) >= 12 else ("***" if key else "")
    return out


def get_public_config() -> dict[str, Any]:
    cfg = _load_raw()
    return {
        "ok": True,
        "enabled": bool(cfg["enabled"]),
        "providers": {k: _mask_entry(v) for k, v in cfg["providers"].items()},
        "custom_instances": [_mask_entry(x) for x in cfg["custom_instances"]],
    }


def update_config(payload: dict[str, Any]) -> dict[str, Any]:
    cfg = _load_raw()
    if "enabled" in payload:
        cfg["enabled"] = bool(payload["enabled"])

    if isinstance(payload.get("provider_update"), dict):
        pu = payload["provider_update"]
        pid = str(pu.get("id") or "").strip().lower()
        if pid in cfg["providers"]:
            target = cfg["providers"][pid]
            if "base_url" in pu and str(pu["base_url"]).strip():
                target["base_url"] = str(pu["base_url"]).strip().rstrip("/")
            if "model_id" in pu and str(pu["model_id"]).strip():
                target["model_id"] = str(pu["model_id"]).strip()
            if "api_key" in pu and pu["api_key"] is not None:
                kval = str(pu["api_key"]).strip()
                if kval == "__CLEAR__":
                    target["api_key"] = ""
                elif kval:
                    target["api_key"] = kval

    if isinstance(payload.get("custom_instance"), dict):
        ci = payload["custom_instance"]
        cid = str(ci.get("id") or "").strip() or f"byo_{uuid.uuid4().hex[:8]}"
        name = str(ci.get("name") or "").strip() or "Custom Model Instance"
        api_format = str(ci.get("api_format") or "openai-compatible").strip().lower()
        if api_format not in ("openai-compatible", "anthropic", "ollama"):
            api_format = "openai-compatible"
        base_url = str(ci.get("base_url") or "").strip().rstrip("/")
        model_id = str(ci.get("model_id") or "").strip()
        if not base_url or not model_id:
            return {"ok": False, "error": "Custom instance requires both base_url and model_id."}
        existing = next((x for x in cfg["custom_instances"] if x.get("id") == cid), None)
        api_key = str(ci.get("api_key") or "").strip()
        if existing is not None:
            existing["name"] = name
            existing["api_format"] = api_format
            existing["base_url"] = base_url
            existing["model_id"] = model_id
            if api_key == "__CLEAR__":
                existing["api_key"] = ""
            elif api_key:
                existing["api_key"] = api_key
        else:
            cfg["custom_instances"].append({
                "id": cid,
                "name": name,
                "api_format": api_format,
                "base_url": base_url,
                "model_id": model_id,
                "api_key": "" if api_key == "__CLEAR__" else api_key,
            })

    _save_raw(cfg)
    return get_public_config()


def delete_custom_instance(instance_id: str) -> dict[str, Any]:
    cfg = _load_raw()
    before = len(cfg["custom_instances"])
    cfg["custom_instances"] = [x for x in cfg["custom_instances"] if x.get("id") != instance_id]
    _save_raw(cfg)
    return {**get_public_config(), "deleted": len(cfg["custom_instances"]) < before}


def _resolve_target(cfg: dict[str, Any], target_id: str) -> dict[str, Any] | None:
    tid = str(target_id or "").strip()
    if tid in cfg["providers"]:
        return cfg["providers"][tid]
    for inst in cfg["custom_instances"]:
        if inst.get("id") == tid:
            return inst
    return None


def _http_json(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    body: dict[str, Any] | None = None,
    timeout: float = 30.0,
) -> tuple[int, dict[str, Any]]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return resp.status, (json.loads(raw) if raw.strip() else {})
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")[:800]
        _dbg.log_comm_error(url, f"External provider HTTP {exc.code}: {err_body}", status_code=exc.code, component="external-providers")
        return exc.code, {"error": f"HTTP {exc.code}", "detail": err_body}
    except Exception as exc:
        _dbg.log_comm_error(url, f"External provider connection error: {exc}", component="external-providers")
        return 0, {"error": str(exc)}


def test_target(target_id: str) -> dict[str, Any]:
    cfg = _load_raw()
    if not cfg.get("enabled"):
        return {"ok": False, "error": "External Model Providers are disabled. Enable them in Hidden Developer Settings first."}
    target = _resolve_target(cfg, target_id)
    if not target:
        return {"ok": False, "error": f"Unknown provider or instance: {target_id}"}

    fmt = target.get("api_format", "openai-compatible")
    base = str(target.get("base_url") or "").rstrip("/")
    key = str(target.get("api_key") or "")
    t0 = time.perf_counter()

    if fmt == "ollama":
        code, data = _http_json(f"{base}/api/tags", timeout=10.0)
        models = [m.get("name") for m in (data.get("models") or []) if isinstance(m, dict)] if code == 200 else []
        return {"ok": code == 200, "status_code": code, "latency_ms": round((time.perf_counter() - t0) * 1000, 1), "models": models[:50], "error": data.get("error")}

    if fmt == "anthropic":
        if not key:
            return {"ok": False, "error": "Anthropic API key not set."}
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01", "Content-Type": "application/json"}
        code, data = _http_json(f"{base}/v1/models", headers=headers, timeout=10.0)
        models = [m.get("id") for m in (data.get("data") or []) if isinstance(m, dict)] if code == 200 else []
        return {"ok": code == 200, "status_code": code, "latency_ms": round((time.perf_counter() - t0) * 1000, 1), "models": models[:50], "error": data.get("error")}

    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    code, data = _http_json(f"{base}/models", headers=headers, timeout=10.0)
    models = [m.get("id") for m in (data.get("data") or []) if isinstance(m, dict)] if code == 200 else []
    return {"ok": code == 200, "status_code": code, "latency_ms": round((time.perf_counter() - t0) * 1000, 1), "models": models[:50], "error": data.get("error")}


def poll_external_model(
    target_id: str,
    prompt: str,
    *,
    system_prompt: str = "",
    model_override: str = "",
    temperature: float = 0.3,
    max_tokens: int = 1024,
) -> dict[str, Any]:
    cfg = _load_raw()
    if not cfg.get("enabled"):
        return {"ok": False, "error": "External Model Providers are disabled. Enable them in Hidden Developer Settings first."}
    target = _resolve_target(cfg, target_id)
    if not target:
        return {"ok": False, "error": f"Unknown provider or instance: {target_id}"}
    prompt_txt = str(prompt or "").strip()
    if not prompt_txt:
        return {"ok": False, "error": "Prompt cannot be empty."}

    fmt = target.get("api_format", "openai-compatible")
    base = str(target.get("base_url") or "").rstrip("/")
    key = str(target.get("api_key") or "")
    model = str(model_override or target.get("model_id") or "").strip()
    t0 = time.perf_counter()

    if fmt == "anthropic":
        if not key:
            return {"ok": False, "error": "Anthropic API key is required."}
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01", "Content-Type": "application/json"}
        body: dict[str, Any] = {
            "model": model,
            "max_tokens": max(64, min(int(max_tokens), 8192)),
            "temperature": float(temperature),
            "messages": [{"role": "user", "content": prompt_txt}],
        }
        if system_prompt:
            body["system"] = system_prompt
        code, data = _http_json(f"{base}/v1/messages", method="POST", headers=headers, body=body, timeout=60.0)
        if code != 200:
            return {"ok": False, "status_code": code, "error": data.get("error") or data.get("detail") or "Anthropic request failed"}
        parts = [b.get("text", "") for b in (data.get("content") or []) if isinstance(b, dict) and b.get("type") == "text"]
        return {"ok": True, "provider": target_id, "model": model, "latency_ms": round((time.perf_counter() - t0) * 1000, 1), "reply": "".join(parts)}

    if fmt == "ollama":
        msgs = ([{"role": "system", "content": system_prompt}] if system_prompt else []) + [{"role": "user", "content": prompt_txt}]
        body = {"model": model, "messages": msgs, "stream": False, "options": {"temperature": float(temperature)}}
        code, data = _http_json(f"{base}/api/chat", method="POST", headers={"Content-Type": "application/json"}, body=body, timeout=90.0)
        if code != 200:
            return {"ok": False, "status_code": code, "error": data.get("error") or data.get("detail") or "Ollama instance request failed"}
        reply = str((data.get("message") or {}).get("content") or "")
        return {"ok": True, "provider": target_id, "model": model, "latency_ms": round((time.perf_counter() - t0) * 1000, 1), "reply": reply}

    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    msgs = ([{"role": "system", "content": system_prompt}] if system_prompt else []) + [{"role": "user", "content": prompt_txt}]
    body = {
        "model": model,
        "messages": msgs,
        "temperature": float(temperature),
        "max_tokens": max(64, min(int(max_tokens), 8192)),
    }
    code, data = _http_json(f"{base}/chat/completions", method="POST", headers=headers, body=body, timeout=60.0)
    if code != 200:
        return {"ok": False, "status_code": code, "error": data.get("error") or data.get("detail") or "OpenAI-compatible request failed"}
    choices = data.get("choices") or []
    reply = str(((choices[0] if choices else {}).get("message") or {}).get("content") or "")
    return {"ok": True, "provider": target_id, "model": model, "latency_ms": round((time.perf_counter() - t0) * 1000, 1), "reply": reply}
