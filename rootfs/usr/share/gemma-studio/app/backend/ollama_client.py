"""Async Ollama REST client with persistent HTTP pooling and capability caching."""

from __future__ import annotations

import json
import os
import re
from typing import Any, AsyncIterator

import httpx

from .catalog import is_gemma_model_name

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
if not OLLAMA_HOST.startswith(("http://", "https://")):
    OLLAMA_HOST = f"http://{OLLAMA_HOST}"

_CLIENT: httpx.AsyncClient | None = None
_CAPS_CACHE: dict[str, dict[str, Any]] = {}


def get_client() -> httpx.AsyncClient:
    """Reuse a single persistent keep-alive HTTP client for minimal latency."""
    global _CLIENT
    if _CLIENT is None or _CLIENT.is_closed:
        _CLIENT = httpx.AsyncClient(
            base_url=OLLAMA_HOST,
            timeout=httpx.Timeout(connect=5.0, read=None, write=30.0, pool=10.0),
            limits=httpx.Limits(max_keepalive_connections=8, max_connections=16),
        )
    return _CLIENT


async def close_client() -> None:
    global _CLIENT
    if _CLIENT is not None and not _CLIENT.is_closed:
        await _CLIENT.aclose()
    _CLIENT = None


def invalidate_caps_cache(model_name: str | None = None) -> None:
    if model_name is None:
        _CAPS_CACHE.clear()
    else:
        _CAPS_CACHE.pop(model_name, None)


def _is_gemma_entry(model_entry: dict[str, Any]) -> bool:
    name = model_entry.get("name") or model_entry.get("model") or ""
    if is_gemma_model_name(name):
        return True
    details = model_entry.get("details") or {}
    family = (details.get("family") or "").lower()
    families = [f.lower() for f in (details.get("families") or [])]
    return "gemma" in family or any("gemma" in f for f in families)



def _estimate_param_billions(param_size: str, model_name: str) -> float:
    for source in (param_size or "", model_name or ""):
        s = source.lower()
        m = re.search(r"(\d+(?:\.\d+)?)\s*b\b", s)
        if m:
            return float(m.group(1))
        m_e = re.search(r"e(\d+(?:\.\d+)?)b", s)
        if m_e:
            return float(m_e.group(1))
        m_m = re.search(r"(\d+(?:\.\d+)?)\s*m\b", s)
        if m_m:
            return float(m_m.group(1)) / 1000.0
    return 0.0

def parse_capabilities(show_data: dict[str, Any], model_name: str = "") -> dict[str, Any]:
    """Normalize Ollama /api/show metadata into structured UI capability flags."""
    raw_caps = [str(c).lower() for c in (show_data.get("capabilities") or [])]
    model_info = show_data.get("model_info") or {}
    details = show_data.get("details") or {}
    thinking_meta = show_data.get("thinking")

    context_length = None
    for k, v in model_info.items():
        if k.endswith(".context_length") and isinstance(v, (int, float)):
            context_length = int(v)
            break

    has_vision = "vision" in raw_caps or any(
        ".vision." in k.lower() or "mmproj" in k.lower() for k in model_info.keys()
    )
    has_audio = "audio" in raw_caps or any(".audio." in k.lower() for k in model_info.keys())
    has_tools = "tools" in raw_caps

    thinking_values: list[Any] = []
    thinking_default: Any = None
    has_thinking = "thinking" in raw_caps

    if isinstance(thinking_meta, dict):
        vals = thinking_meta.get("values")
        if isinstance(vals, list):
            thinking_values = vals
            if vals == [False]:
                has_thinking = False
            elif any(v is not False for v in vals):
                has_thinking = True
        thinking_default = thinking_meta.get("default")

    if has_thinking and not thinking_values:
        thinking_values = [False, True]

    is_embedding = "embedding" in raw_caps and "completion" not in raw_caps
    params_b = _estimate_param_billions(details.get("parameter_size", ""), model_name)
    ctx_ok = (context_length is None) or (context_length >= 8192)
    agentic_capable = (not is_embedding) and has_tools and (params_b >= 3.8) and ctx_ok
    if agentic_capable and has_thinking:
        agentic_tier = "full"
        agentic_reason = f"{details.get('parameter_size') or f'{params_b:g}B'} with native tool calling & reasoning — ready for long-term multi-step agent tasks."
    elif agentic_capable:
        agentic_tier = "standard"
        agentic_reason = f"{details.get('parameter_size') or f'{params_b:g}B'} with native tool calling — ready for multi-step agent tasks."
    else:
        agentic_tier = "none"
        if is_embedding:
            agentic_reason = "Embedding-only model."
        elif not has_tools:
            agentic_reason = "Chat-focused model (no native tool calling)."
        elif params_b < 3.8:
            agentic_reason = f"Compact fast-chat model ({details.get('parameter_size') or f'{params_b:g}B'}) — best kept in Quick Chat mode."
        else:
            agentic_reason = "Context window too small for long-term agent workflows."

    return {
        "model": model_name,
        "capabilities": raw_caps,
        "vision": has_vision,
        "tools": has_tools,
        "thinking": has_thinking,
        "thinking_values": thinking_values,
        "thinking_default": thinking_default,
        "audio": has_audio,
        "embedding_only": is_embedding,
        "agentic_capable": agentic_capable,
        "agentic_tier": agentic_tier,
        "agentic_reason": agentic_reason,
        "context_length": context_length,
        "family": details.get("family", ""),
        "families": details.get("families") or [],
        "parameter_size": details.get("parameter_size", ""),
        "quantization_level": details.get("quantization_level", ""),
        "parameters": show_data.get("parameters", ""),
    }


async def check_ollama_health() -> dict[str, Any]:
    try:
        r = await get_client().get("/api/version", timeout=3.0)
        if r.status_code == 200:
            return {"online": True, "host": OLLAMA_HOST, "version": r.json().get("version", "")}
    except Exception as exc:
        return {"online": False, "host": OLLAMA_HOST, "error": str(exc)}
    return {"online": False, "host": OLLAMA_HOST, "error": "Unexpected status"}


async def list_running_models() -> dict[str, dict[str, Any]]:
    try:
        r = await get_client().get("/api/ps", timeout=5.0)
        if r.status_code != 200:
            return {}
        data = r.json()
        running: dict[str, dict[str, Any]] = {}
        for m in data.get("models") or []:
            name = m.get("name") or m.get("model") or ""
            running[name] = {
                "size": m.get("size", 0),
                "size_vram": m.get("size_vram", 0),
                "expires_at": m.get("expires_at", ""),
            }
        return running
    except Exception:
        return {}


async def list_gemma_models() -> list[dict[str, Any]]:
    r = await get_client().get("/api/tags", timeout=10.0)
    r.raise_for_status()
    tags = r.json().get("models") or []

    running = await list_running_models()
    gemma_models: list[dict[str, Any]] = []
    for m in tags:
        if not _is_gemma_entry(m):
            continue
        name = m.get("name") or m.get("model") or ""
        details = m.get("details") or {}
        run_info = running.get(name)
        gemma_models.append(
            {
                "name": name,
                "size": m.get("size", 0),
                "modified_at": m.get("modified_at", ""),
                "family": details.get("family", ""),
                "parameter_size": details.get("parameter_size", ""),
                "quantization_level": details.get("quantization_level", ""),
                "loaded": run_info is not None,
                "loaded_size": run_info.get("size", 0) if run_info else 0,
            }
        )
    gemma_models.sort(key=lambda x: (not x["loaded"], x["name"].lower()))
    return gemma_models


async def inspect_model(model_name: str, *, force_refresh: bool = False) -> dict[str, Any]:
    if not force_refresh and model_name in _CAPS_CACHE:
        return _CAPS_CACHE[model_name]
    r = await get_client().post("/api/show", json={"model": model_name}, timeout=15.0)
    r.raise_for_status()
    caps = parse_capabilities(r.json(), model_name=model_name)
    _CAPS_CACHE[model_name] = caps
    return caps


async def unload_model(model_name: str) -> None:
    await get_client().post(
        "/api/generate",
        json={"model": model_name, "keep_alive": 0, "prompt": ""},
        timeout=15.0,
    )


async def delete_model(model_name: str) -> None:
    r = await get_client().request("DELETE", "/api/delete", json={"model": model_name}, timeout=30.0)
    r.raise_for_status()
    invalidate_caps_cache(model_name)


async def stream_pull_model(model_tag: str) -> AsyncIterator[dict[str, Any]]:
    async with get_client().stream(
        "POST",
        "/api/pull",
        json={"model": model_tag, "stream": True},
    ) as resp:
        resp.raise_for_status()
        async for line in resp.aiter_lines():
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue
    invalidate_caps_cache(model_tag)


async def stream_chat(payload: dict[str, Any]) -> AsyncIterator[dict[str, Any]]:
    if payload.get("keep_alive") is None:
        payload = {**payload, "keep_alive": -1}
    async with get_client().stream("POST", "/api/chat", json=payload) as resp:
        if resp.status_code >= 400:
            body = await resp.aread()
            raise RuntimeError(
                f"Ollama returned HTTP {resp.status_code}: {body.decode('utf-8', errors='replace')}"
            )
        async for line in resp.aiter_lines():
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


async def create_custom_model(
    name: str,
    from_model: str,
    system: str = "",
    parameters: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Create a custom Gemma Modelfile clone natively inside Ollama via /api/create."""
    payload: dict[str, Any] = {"model": name, "from": from_model, "stream": False}
    if system.strip():
        payload["system"] = system.strip()
    if parameters:
        payload["parameters"] = parameters
    r = await get_client().post("/api/create", json=payload, timeout=120.0)
    r.raise_for_status()
    invalidate_caps_cache(name)
    return r.json()
