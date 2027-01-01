"""Built-in Cloud Gemini API client (SSE streaming, Google Search grounding, Thinking, Vision & Tool Calling).

Uses pure `httpx` against Google's official Generative Language REST API with the user's saved Gemini API key
(shared with the Model Advisor) — zero extra Python dependencies and zero local RAM/CPU inference load.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, AsyncIterator

import httpx

from . import advisor, db, ollama_client

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"

CLOUD_GEMINI_MODELS: list[dict[str, Any]] = [
    {
        "name": "gemini:gemini-3.5-flash-lite",
        "api_id": "gemini-3.5-flash-lite",
        "label": "✦ Gemini 3.5 Flash-Lite (Cloud · Fast + High Free RPM)",
        "parameter_size": "Cloud Lite",
        "quantization_level": "API",
        "context_length": 1048576,
        "thinking": True,
        "vision": True,
        "tools": True,
        "cloud": True,
    },
    {
        "name": "gemini:gemini-3.8-flash",
        "api_id": "gemini-3.8-flash",
        "label": "✦ Gemini 3.8 Flash (Cloud · Deep / 2.5 Pro Replacement)",
        "parameter_size": "Cloud 3.8",
        "quantization_level": "API",
        "context_length": 1048576,
        "thinking": True,
        "vision": True,
        "tools": True,
        "cloud": True,
    },
    {
        "name": "gemini:gemini-3-flash-preview",
        "api_id": "gemini-3-flash-preview",
        "label": "✦ Gemini 3 Flash Preview (Cloud)",
        "parameter_size": "Cloud 3",
        "quantization_level": "API",
        "context_length": 1048576,
        "thinking": True,
        "vision": True,
        "tools": True,
        "cloud": True,
    },
    {
        "name": "gemini:gemini-4-hydrogen",
        "api_id": "gemini-4-hydrogen",
        "label": "✦ Gemini 4 Hydrogen (Cloud · Free Tier)",
        "parameter_size": "Cloud 4",
        "quantization_level": "API",
        "context_length": 1048576,
        "thinking": True,
        "vision": True,
        "tools": True,
        "cloud": True,
    },
]

CLOUD_MODEL_MAP = {m["name"]: m for m in CLOUD_GEMINI_MODELS}

CROSS_MODEL_TOOL_IDS = {"consult_peer_model", "search_shared_chats"}

CROSS_MODEL_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "id": "consult_peer_model",
        "label": "Gemma ↔ Gemini Live Bridge",
        "category": "bridge",
        "description": "Let local Gemma ask Cloud Gemini (or Cloud Gemini ask local Gemma) for help, web facts, or a second opinion.",
        "schema": {
            "type": "function",
            "function": {
                "name": "consult_peer_model",
                "description": "Send a focused sub-task or question to your peer model: pass target='gemini' (from local Gemma) for live web research or deep reasoning, or target='gemma' (from Cloud Gemini) to run a local private check on Ollama.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "target": {"type": "string", "description": "'gemini' (Cloud Gemini) or 'gemma' (installed local Gemma model)."},
                        "prompt": {"type": "string", "description": "Clear, self-contained question or sub-task for the peer model."},
                    },
                    "required": ["target", "prompt"],
                },
            },
        },
    },
    {
        "id": "search_shared_chats",
        "label": "Shared Gemma + Gemini Chat Memory",
        "category": "bridge",
        "description": "Search across ALL local Gemma chats, built-in Gemini chats, and Gemini Link Vault so both models share full context.",
        "schema": {
            "type": "function",
            "function": {
                "name": "search_shared_chats",
                "description": "Search prior conversations from BOTH local Gemma models and built-in Cloud Gemini (plus the Gemini Link Vault) to retrieve shared project context.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Keywords or topic to find across all Gemma and Gemini chats."},
                    },
                    "required": ["query"],
                },
            },
        },
    },
]


def is_cloud_gemini(model_name: str) -> bool:
    return (model_name or "").startswith("gemini:")


def get_cloud_capabilities(model_name: str) -> dict[str, Any]:
    meta = CLOUD_MODEL_MAP.get(model_name) or CLOUD_GEMINI_MODELS[0]
    has_key = bool(advisor.get_gemini_key())
    return {
        "model": model_name,
        "capabilities": ["completion", "vision", "tools", "thinking", "cloud"],
        "vision": True,
        "tools": True,
        "thinking": True,
        "thinking_values": [False, True],
        "thinking_default": True,
        "audio": False,
        "embedding_only": False,
        "agentic_capable": True,
        "agentic_tier": "full",
        "agentic_reason": "Cloud Gemini with 1M context, native Google Search, reasoning, and full local tool access.",
        "context_length": meta["context_length"],
        "family": "gemini-cloud",
        "families": ["gemini"],
        "parameter_size": meta["parameter_size"],
        "quantization_level": "API Ready" if has_key else "API Key Needed",
        "parameters": "",
        "cloud": True,
        "has_api_key": has_key,
    }


def _ollama_tools_to_gemini_decls(tool_schemas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    decls = []
    for t in tool_schemas:
        fn = t.get("function") or {}
        if not fn.get("name"):
            continue
        params = fn.get("parameters") or {"type": "object", "properties": {}}
        decls.append({
            "name": fn["name"],
            "description": fn.get("description", ""),
            "parameters": params,
        })
    return decls


def _ollama_messages_to_gemini_payload(
    ollama_messages: list[dict[str, Any]],
    *,
    tool_schemas: list[dict[str, Any]] | None = None,
    web_grounding: bool = False,
    think_param: Any = None,
    runtime_options: dict[str, Any] | None = None,
) -> dict[str, Any]:
    sys_parts: list[dict[str, str]] = []
    contents: list[dict[str, Any]] = []

    for m in ollama_messages:
        role = m.get("role", "user")
        text = m.get("content") or ""
        if role == "system":
            if text.strip():
                sys_parts.append({"text": text.strip()})
            continue
        if role == "tool":
            contents.append({
                "role": "user",
                "parts": [{
                    "functionResponse": {
                        "name": m.get("name") or "tool",
                        "response": {"result": text[:14000]},
                    }
                }],
            })
            continue
        g_role = "model" if role == "assistant" else "user"
        parts: list[dict[str, Any]] = []
        if text:
            parts.append({"text": text})
        for img_b64 in m.get("images") or []:
            parts.append({"inlineData": {"mimeType": "image/png", "data": img_b64}})
        for tc in m.get("tool_calls") or []:
            fn = tc.get("function") or {}
            if fn.get("name"):
                parts.append({"functionCall": {"name": fn["name"], "args": fn.get("arguments") or {}}})
        if parts:
            contents.append({"role": g_role, "parts": parts})

    payload: dict[str, Any] = {"contents": contents or [{"role": "user", "parts": [{"text": "Hello"}]}]}
    if sys_parts:
        payload["systemInstruction"] = {"parts": sys_parts}

    gen_cfg: dict[str, Any] = {}
    opts = runtime_options or {}
    if opts.get("temperature") is not None:
        gen_cfg["temperature"] = float(opts["temperature"])
    if opts.get("top_p") is not None:
        gen_cfg["topP"] = float(opts["top_p"])
    if opts.get("top_k") is not None:
        gen_cfg["topK"] = int(opts["top_k"])
    if opts.get("num_predict") and int(opts["num_predict"]) > 0:
        gen_cfg["maxOutputTokens"] = int(opts["num_predict"])
    if think_param is False:
        gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}
    elif think_param is True:
        gen_cfg["thinkingConfig"] = {"includeThoughts": True}
    if gen_cfg:
        payload["generationConfig"] = gen_cfg

    gemini_tools: list[dict[str, Any]] = []
    if tool_schemas:
        decls = _ollama_tools_to_gemini_decls(tool_schemas)
        if decls:
            gemini_tools.append({"functionDeclarations": decls})
    elif web_grounding:
        # Native Google Search grounding when no custom function declarations are attached
        gemini_tools.append({"googleSearch": {}})
    if gemini_tools:
        payload["tools"] = gemini_tools

    return payload


async def stream_gemini_chat(
    model_name: str,
    ollama_messages: list[dict[str, Any]],
    *,
    tool_schemas: list[dict[str, Any]] | None = None,
    web_grounding: bool = False,
    think_param: Any = None,
    runtime_options: dict[str, Any] | None = None,
) -> AsyncIterator[dict[str, Any]]:
    """Stream Cloud Gemini response normalized to the exact same chunk shape as ollama_client.stream_chat."""
    api_key = advisor.get_gemini_key()
    if not api_key:
        raise RuntimeError(
            "No Gemini API key configured yet. Open 'Gemini Link' (or click 'Gemini Key' on the New Chat screen) "
            "and paste your Google AI Studio API key to chat with Cloud Gemini."
        )
    api_id = (CLOUD_MODEL_MAP.get(model_name) or {}).get("api_id") or model_name.split(":", 1)[-1]
    payload = _ollama_messages_to_gemini_payload(
        ollama_messages,
        tool_schemas=tool_schemas,
        web_grounding=web_grounding,
        think_param=think_param,
        runtime_options=runtime_options,
    )
    url = f"{GEMINI_API_BASE}/models/{api_id}:streamGenerateContent"
    prompt_tokens = 0
    eval_tokens = 0

    async with httpx.AsyncClient(timeout=httpx.Timeout(connect=10.0, read=120.0, write=30.0, pool=10.0)) as client:
        for _attempt in range(2):
            req_ctx = client.stream("POST", url, params={"alt": "sse", "key": api_key}, json=payload)
            resp = await req_ctx.__aenter__()
            if resp.status_code == 503 and _attempt < 1:
                await resp.aread()
                await req_ctx.__aexit__(None, None, None)
                await asyncio.sleep(1.5)
                continue
            break
        try:
            if resp.status_code == 429:
                raw_err = (await resp.aread()).decode("utf-8", errors="replace")[:500]
                hint = "Wait ~15–60s and retry"
                low = raw_err.lower()
                if "perday" in low or "per day" in low or "rpd" in low:
                    hint = "Daily quota hit — resets at midnight PT, or switch to a Flash-Lite model"
                elif "perminute" in low or "per minute" in low or "rpm" in low or "tpm" in low:
                    hint = "Per-minute RPM/TPM limit hit (not your whole key!) — wait ~15–60s or use gemini-3.5-flash-lite"
                raise RuntimeError(f"Gemini API HTTP 429 ({hint}). Details: {raw_err}")
            if resp.status_code == 503:
                raise RuntimeError("Gemini API is temporarily overloaded (HTTP 503). Please retry shortly or continue locally.")
            if resp.status_code >= 400:
                err_body = (await resp.aread()).decode("utf-8", errors="replace")[:500]
                raise RuntimeError(f"Gemini API error ({resp.status_code}): {err_body}")
            async for line in resp.aiter_lines():
                if not line.startswith("data:"):
                    continue
                raw = line[5:].strip()
                if not raw or raw == "[DONE]":
                    continue
                try:
                    data = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                usage = data.get("usageMetadata") or {}
                if usage.get("promptTokenCount"):
                    prompt_tokens = int(usage["promptTokenCount"])
                if usage.get("candidatesTokenCount"):
                    eval_tokens = int(usage["candidatesTokenCount"])

                cands = data.get("candidates") or []
                if not cands:
                    continue
                parts = ((cands[0].get("content") or {}).get("parts")) or []
                msg: dict[str, Any] = {}
                t_calls: list[dict[str, Any]] = []
                for part in parts:
                    if part.get("thought") and part.get("text"):
                        msg["thinking"] = msg.get("thinking", "") + part["text"]
                    elif part.get("text"):
                        msg["content"] = msg.get("content", "") + part["text"]
                    elif part.get("functionCall"):
                        fc = part["functionCall"]
                        t_calls.append({"function": {"name": fc.get("name", ""), "arguments": fc.get("args") or {}}})
                if t_calls:
                    msg["tool_calls"] = t_calls
                if msg:
                    yield {"message": msg, "done": False}

        finally:
            await req_ctx.__aexit__(None, None, None)

    yield {
        "message": {},
        "done": True,
        "eval_count": eval_tokens,
        "eval_duration": 0,
        "prompt_eval_count": prompt_tokens,
    }


async def execute_cross_model_tool(name: str, args: dict[str, Any]) -> str:
    if name == "search_shared_chats":
        q = str(args.get("query", "")).strip()
        convs = db.list_conversations(search=q)[:8]
        vault = db.list_gemini_imports(search=q)[:6]
        lines: list[str] = []
        if convs:
            lines.append("=== Shared Gemma & Cloud Gemini Conversations ===")
            for c in convs:
                full = db.get_conversation(c["id"]) or {}
                msgs = full.get("messages") or []
                tail = " | ".join(f"{m['role']}: {' '.join((m.get('content') or '').split())[:180]}" for m in msgs[-3:])
                lines.append(f"- [{c['model']}] {c['title']} ({c['updated_at'][:10]}): {tail}")
        if vault:
            lines.append("\n=== Imported Gemini Link Vault ===")
            for v in vault:
                snip = " ".join((v.get("content") or "").split())[:220]
                lines.append(f"- [{v['id']}] {v['title']}: {snip}…")
        return "\n".join(lines) if lines else f"No shared Gemma/Gemini chats matched '{q}'."

    if name == "consult_peer_model":
        target = str(args.get("target", "gemini")).strip().lower()
        prompt = str(args.get("prompt", "")).strip()
        if not prompt:
            return "Provide a prompt for the peer model."

        if target.startswith("gemini"):
            api_key = advisor.get_gemini_key()
            if not api_key:
                return "Cloud Gemini API key is not set yet. Add a Google AI Studio key in Gemini Link to let local Gemma consult Cloud Gemini."
            out = ""
            async for chunk in stream_gemini_chat(
                "gemini:gemini-3.5-flash-lite",
                [{"role": "user", "content": prompt}],
                web_grounding=True,
                think_param=False,
            ):
                out += (chunk.get("message") or {}).get("content", "")
            return f"[Response from Cloud Gemini 2.5 Flash]\n{out.strip() or '(empty response)'}"

        # Consult local Gemma via Ollama
        try:
            local_models = await ollama_client.list_gemma_models()
        except Exception as exc:
            return f"Could not reach local Ollama Gemma models: {exc}"
        if not local_models:
            return "No local Gemma models are installed in Ollama."
        chosen = local_models[0]["name"]
        out = ""
        async for chunk in ollama_client.stream_chat({
            "model": chosen,
            "messages": [{"role": "user", "content": prompt}],
            "stream": True,
            "options": {"num_thread": 3, "num_ctx": 4096},
        }):
            out += (chunk.get("message") or {}).get("content", "")
        return f"[Response from Local Gemma ({chosen})]\n{out.strip() or '(empty response)'}"

    return f"Unknown cross-model tool: {name}"


# ===== v8.7.2: Live Cloud Gemini Model Discovery & Cache =====
_CLOUD_CACHE_PATH = Path.home() / ".config" / "gemma-suite" / "cloud_models_cache.json"
_SKIP_TOKENS = ("embedding", "imagen", "veo", "lyria", "tts", "audio", "live", "transcribe", "nano-banana", "robotics", "computer-use", "image")
_LEGACY_PREFIXES = ("gemini-1.0", "gemini-1.5", "gemini-2.0", "gemini-2.5", "gemini-3-pro-preview")


def _filter_chat_model(raw: dict[str, Any]) -> dict[str, Any] | None:
    methods = raw.get("supportedGenerationMethods") or []
    if "generateContent" not in methods:
        return None
    full_name = str(raw.get("name") or "")
    api_id = full_name.split("/", 1)[-1].strip()
    low = api_id.lower()
    if not low.startswith(("gemini-", "gemma-")):
        return None
    if any(low.startswith(p) for p in _LEGACY_PREFIXES):
        return None
    if any(tok in low for tok in _SKIP_TOKENS):
        return None
    display = str(raw.get("displayName") or api_id).strip()
    return {
        "name": f"gemini:{api_id}",
        "api_id": api_id,
        "label": f"✦ {display} (Cloud · Live)",
        "parameter_size": "Cloud",
        "quantization_level": "API",
        "context_length": int(raw.get("inputTokenLimit") or 1048576),
        "thinking": bool(raw.get("thinking", False)),
        "vision": True,
        "tools": True,
        "cloud": True,
    }


def _apply_cached_models() -> list[dict[str, Any]]:
    if not _CLOUD_CACHE_PATH.is_file():
        return list(CLOUD_GEMINI_MODELS)
    try:
        data = json.loads(_CLOUD_CACHE_PATH.read_text(encoding="utf-8"))
        models = data.get("models") if isinstance(data, dict) else None
        if isinstance(models, list) and models:
            CLOUD_MODEL_MAP.clear()
            for m in models:
                CLOUD_MODEL_MAP[m["name"]] = m
            CLOUD_GEMINI_MODELS[:] = models
            return models
    except Exception:
        pass
    return list(CLOUD_GEMINI_MODELS)


def get_cached_cloud_models() -> dict[str, Any]:
    models = _apply_cached_models()
    updated_at = None
    if _CLOUD_CACHE_PATH.is_file():
        try:
            updated_at = json.loads(_CLOUD_CACHE_PATH.read_text(encoding="utf-8")).get("updated_at")
        except Exception:
            pass
    return {"ok": True, "count": len(models), "updated_at": updated_at, "models": models}


async def refresh_cloud_models(timeout: float = 12.0) -> dict[str, Any]:
    """Query Google AI Studio /v1beta/models live, filter to chat models, and cache locally."""
    import time

    api_key = advisor.get_gemini_key()
    if not api_key:
        return {"ok": False, "error": "Add a Gemini API key first to refresh live cloud models.", "models": list(CLOUD_GEMINI_MODELS)}
    url = f"{GEMINI_API_BASE}/models"
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.get(url, params={"key": api_key, "pageSize": 200})
            if resp.status_code >= 400:
                return {"ok": False, "error": f"Google API returned HTTP {resp.status_code}: {resp.text[:300]}", "models": list(CLOUD_GEMINI_MODELS)}
            raw_models = (resp.json() or {}).get("models") or []
    except Exception as exc:
        return {"ok": False, "error": str(exc), "models": list(CLOUD_GEMINI_MODELS)}

    filtered: list[dict[str, Any]] = []
    seen: set[str] = set()
    for r in raw_models:
        item = _filter_chat_model(r)
        if item and item["api_id"] not in seen:
            seen.add(item["api_id"])
            filtered.append(item)

    if not filtered:
        return {"ok": False, "error": "No compatible chat models returned by Google API.", "models": list(CLOUD_GEMINI_MODELS)}

    # Sort newest-looking names first (descending lexicographical works cleanly for gemini-4 / gemini-3.8 / gemini-3.5)
    filtered.sort(key=lambda m: m["api_id"], reverse=True)
    CLOUD_GEMINI_MODELS[:] = filtered
    CLOUD_MODEL_MAP.clear()
    for m in filtered:
        CLOUD_MODEL_MAP[m["name"]] = m

    _CLOUD_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    ts = int(time.time())
    _CLOUD_CACHE_PATH.write_text(json.dumps({"updated_at": ts, "models": filtered}, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "count": len(filtered), "updated_at": ts, "models": filtered}


_apply_cached_models()
