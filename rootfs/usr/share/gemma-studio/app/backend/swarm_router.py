"""Gemma Suite v10.5.2 — Specialist Swarm Mesh Mode (swarm).

Third mesh execution mode alongside offload and pool:
  - Each node runs its own best-fit quantized local model independently.
  - Master node decomposes a multi-part prompt into 2-6 targeted sub-prompts.
  - Capability matchmaker routes each sub-prompt to the strongest matching node.
  - Workers execute in parallel with token caps and timeouts.
  - Master synthesizes all outputs into one unified cumulative answer with full trace.
"""
from __future__ import annotations

import concurrent.futures
import json
import re
import time
import urllib.error
import urllib.request
from typing import Any

from . import db, token_optimizer, workload_tracker

CONFIG_PATH = db.DATA_DIR / "swarm_config.json"

ALL_SPECIALTIES = ("code", "math", "reasoning", "writing", "vision", "fast_qa", "general")

DEFAULT_SWARM_CONFIG: dict[str, Any] = {
    "enabled": True,
    "max_subtasks": 4,
    "worker_max_tokens": 600,
    "worker_timeout_s": 25.0,
    "auto_min_words": 18,
    "node_specialties": {},
}

_SPECIALTY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "code": ("code", "script", "python", "kotlin", "javascript", "api", "endpoint", "bug", "debug", "refactor", "fastapi", "sql", "bash", "function"),
    "math": ("math", "calculate", "equation", "formula", "budget", "percent", "ratio", "split", "algebra", "stats", "vram"),
    "reasoning": ("architect", "architecture", "design", "compare", "trade-off", "analyze", "audit", "plan", "strategy", "security", "root cause"),
    "writing": ("write", "draft", "document", "guide", "manual", "email", "summary", "readme", "notes", "explain", "checklist"),
    "vision": ("image", "photo", "screenshot", "diagram", "ocr", "visual", "camera", "chart"),
    "fast_qa": ("quick", "list", "edge case", "check", "verify", "short", "bullets"),
}


def get_swarm_config() -> dict[str, Any]:
    cfg = dict(DEFAULT_SWARM_CONFIG)
    if CONFIG_PATH.exists():
        try:
            raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                cfg["enabled"] = bool(raw.get("enabled", cfg["enabled"]))
                cfg["max_subtasks"] = max(2, min(6, int(raw.get("max_subtasks") or cfg["max_subtasks"])))
                cfg["worker_max_tokens"] = max(128, min(2048, int(raw.get("worker_max_tokens") or cfg["worker_max_tokens"])))
                cfg["worker_timeout_s"] = max(5.0, min(120.0, float(raw.get("worker_timeout_s") or cfg["worker_timeout_s"])))
                cfg["auto_min_words"] = max(6, min(120, int(raw.get("auto_min_words") or cfg["auto_min_words"])))
                if isinstance(raw.get("node_specialties"), dict):
                    cfg["node_specialties"] = {
                        str(k): [str(s) for s in v if str(s) in ALL_SPECIALTIES]
                        for k, v in raw["node_specialties"].items()
                        if isinstance(v, list)
                    }
        except Exception:
            pass
    return {"ok": True, **cfg}


def save_swarm_config(updates: dict[str, Any]) -> dict[str, Any]:
    cur = get_swarm_config()
    cur.pop("ok", None)
    if "enabled" in updates:
        cur["enabled"] = bool(updates["enabled"])
    if "max_subtasks" in updates and updates["max_subtasks"] is not None:
        cur["max_subtasks"] = max(2, min(6, int(updates["max_subtasks"])))
    if "worker_max_tokens" in updates and updates["worker_max_tokens"] is not None:
        cur["worker_max_tokens"] = max(128, min(2048, int(updates["worker_max_tokens"])))
    if "worker_timeout_s" in updates and updates["worker_timeout_s"] is not None:
        cur["worker_timeout_s"] = max(5.0, min(120.0, float(updates["worker_timeout_s"])))
    if "auto_min_words" in updates and updates["auto_min_words"] is not None:
        cur["auto_min_words"] = max(6, min(120, int(updates["auto_min_words"])))
    if isinstance(updates.get("node_specialties"), dict):
        merged = dict(cur.get("node_specialties") or {})
        for k, v in updates["node_specialties"].items():
            if isinstance(v, list):
                merged[str(k)] = [str(s) for s in v if str(s) in ALL_SPECIALTIES]
        cur["node_specialties"] = merged
    db.DATA_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(cur, indent=2), encoding="utf-8")
    return get_swarm_config()


def infer_specialties(model_name: str = "", vram_gb: float = 0.0) -> list[str]:
    m = (model_name or "").lower()
    tags: list[str] = []
    if any(k in m for k in ("codegemma", "gemma4", "gemma-4", "gemini", "code")):
        tags.append("code")
    if any(k in m for k in ("math", "gemma4", "gemma3", "gemini")):
        tags.append("math")
    if any(k in m for k in ("vision", "paligemma", "gemma-4", "gemma4", "gemma-3", "gemma3", "gemini")):
        tags.append("vision")
    if any(k in m for k in ("think", "reason", "gemma4", "27b", "31b", "gemini-2.5", "gemini-3")):
        tags.append("reasoning")
    if any(k in m for k in ("1b", "2b", "3b", "4b", "mini", "nano", "flash", "tiny")) or (0 < vram_gb <= 6):
        tags.append("fast_qa")
    if not tags or any(k in m for k in ("instruct", "chat", "gemma", "gemini", "codegemma", "medgemma")):
        if "writing" not in tags:
            tags.append("writing")
    if vram_gb >= 12 and "reasoning" not in tags:
        tags.append("reasoning")
    tags.append("general")
    seen: set[str] = set()
    return [t for t in tags if not (t in seen or seen.add(t))]


def build_capability_registry(nodes: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    cfg = get_swarm_config()
    overrides = cfg.get("node_specialties") or {}
    registry: list[dict[str, Any]] = []
    for raw in (nodes or []):
        if not isinstance(raw, dict):
            continue
        if raw.get("enabled") is False or raw.get("online") is False:
            continue
        name = str(raw.get("name") or raw.get("host") or "node").strip()
        model = str(raw.get("model") or raw.get("active_model") or "").strip()
        vram_gb = float(raw.get("vram_gb") or raw.get("ram_free_gb") or 0.0)
        rtt_ms = float(raw.get("rtt_ms") or 50.0)
        explicit = overrides.get(name) or raw.get("specialties") or []
        specs = [str(s) for s in explicit if str(s) in ALL_SPECIALTIES]
        if not specs:
            specs = infer_specialties(model, vram_gb)
        registry.append({
            "name": name,
            "host": str(raw.get("host") or ""),
            "endpoint": str(raw.get("endpoint") or ""),
            "model": model or "local-default",
            "vram_gb": round(vram_gb, 2),
            "rtt_ms": round(rtt_ms, 2),
            "is_master": bool(raw.get("is_master", False)),
            "specialties": specs,
        })
    return registry


def detect_prompt_specialties(prompt: str) -> list[str]:
    text = (prompt or "").lower()
    hits: list[str] = []
    for spec, kws in _SPECIALTY_KEYWORDS.items():
        if any(kw in text for kw in kws):
            hits.append(spec)
    return hits or ["general"]


def should_use_swarm(prompt: str, preferred_mode: str = "auto", online_count: int = 0) -> tuple[bool, str]:
    cfg = get_swarm_config()
    if preferred_mode == "swarm":
        return True, "User explicitly selected swarm mode."
    if preferred_mode in ("local", "offload", "pool"):
        return False, f"User forced {preferred_mode} mode."
    if not cfg.get("enabled", True):
        return False, "Swarm mode disabled in swarm_config.json."
    if online_count < 2:
        return False, "Need at least 2 online nodes for specialist swarm orchestration."
    words = len((prompt or "").split())
    if words < int(cfg.get("auto_min_words", 18)):
        return False, f"Short prompt ({words} words) — skipping decomposition overhead."
    specs = detect_prompt_specialties(prompt)
    multi_part = len(specs) >= 2 or bool(re.search(r"(\band\b.*\band\b|;|1\)|2\)|\n- )", prompt or "", re.I))
    if multi_part:
        return True, f"Multi-specialty/multi-part prompt ({', '.join(specs)}) fits {online_count} online nodes."
    return False, "Single-topic prompt — single-node offload/local is faster."


def match_subtask_to_node(specialty: str, registry: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not registry:
        return None

    def score(n: dict[str, Any]) -> tuple[float, float]:
        s = 0.0
        specs = n.get("specialties") or []
        if specialty in specs:
            s += 100.0
        elif "general" in specs:
            s += 20.0
        s += min(40.0, float(n.get("vram_gb") or 0.0) * 1.5)
        if not n.get("is_master"):
            s += 12.0  # prefer keeping master free for synthesis
        rtt = float(n.get("rtt_ms") or 50.0)
        s -= min(25.0, rtt * 0.25)
        return (s, -rtt)

    return max(registry, key=score)


def parse_decomposition_json(raw_text: str, fallback_prompt: str, max_subtasks: int = 4) -> list[dict[str, str]]:
    """Parse master model JSON decomposition safely; returns [] if malformed."""
    text = (raw_text or "").strip()
    m = re.search(r"\{[\s\S]*\}", text)
    if not m:
        return []
    try:
        data = json.loads(m.group(0))
        items = data.get("subtasks") if isinstance(data, dict) else None
        if not isinstance(items, list):
            return []
        cleaned: list[dict[str, str]] = []
        for idx, it in enumerate(items[:max_subtasks], start=1):
            if not isinstance(it, dict):
                continue
            sp = str(it.get("prompt") or "").strip()
            if not sp:
                continue
            spec = str(it.get("specialty") or "general").strip().lower()
            if spec not in ALL_SPECIALTIES:
                spec = "general"
            cleaned.append({
                "id": str(it.get("id") or f"t{idx}"),
                "specialty": spec,
                "prompt": sp,
            })
        return cleaned if len(cleaned) >= 2 else []
    except Exception:
        return []


def decompose_prompt(prompt: str, registry: list[dict[str, Any]], max_subtasks: int | None = None) -> list[dict[str, Any]]:
    cfg = get_swarm_config()
    cap = max(2, min(6, int(max_subtasks or cfg["max_subtasks"])))
    specs = detect_prompt_specialties(prompt)
    clauses = [
        c.strip(" .;-")
        for c in re.split(r"(?:\n+|;\s*|\b(?:and then|also|plus|additionally)\b)", prompt or "", flags=re.I)
        if len(c.strip()) >= 8
    ]

    subtasks: list[dict[str, str]] = []
    if len(clauses) >= 2:
        for i, clause in enumerate(clauses[:cap], start=1):
            c_specs = detect_prompt_specialties(clause)
            subtasks.append({"id": f"t{i}", "specialty": c_specs[0], "prompt": clause})
    else:
        chosen = specs[:cap] if len(specs) >= 2 else ["reasoning", "fast_qa"]
        for i, sp in enumerate(chosen, start=1):
            subtasks.append({
                "id": f"t{i}",
                "specialty": sp,
                "prompt": f"[{sp.upper()} focus] Address the {sp} aspect concisely for: {prompt.strip()}",
            })

    planned: list[dict[str, Any]] = []
    for st in subtasks:
        target = match_subtask_to_node(st["specialty"], registry)
        planned.append({
            **st,
            "node": target["name"] if target else "local-master",
            "model": target["model"] if target else "local-default",
            "endpoint": target["endpoint"] if target else "",
            "rtt_ms": target["rtt_ms"] if target else 0.0,
        })
    return planned


def build_plan(prompt: str, nodes: list[dict[str, Any]] | None = None, preferred_mode: str = "swarm") -> dict[str, Any]:
    registry = build_capability_registry(nodes)
    use_swarm, reason = should_use_swarm(prompt, preferred_mode=preferred_mode, online_count=len(registry))
    if not use_swarm:
        return {
            "ok": True,
            "mode": "offload" if registry else "local",
            "use_swarm": False,
            "reason": reason,
            "registry": registry,
            "subtasks": [],
            "fallback": True,
        }
    subtasks = decompose_prompt(prompt, registry)
    return {
        "ok": True,
        "mode": "swarm",
        "use_swarm": True,
        "reason": reason,
        "registry": registry,
        "subtasks": subtasks,
        "worker_max_tokens": get_swarm_config()["worker_max_tokens"],
        "fallback": False,
    }


def _call_worker_http(task: dict[str, Any], max_tokens: int, timeout_s: float) -> dict[str, Any]:
    endpoint = str(task.get("endpoint") or "").strip().rstrip("/")
    t0 = time.monotonic()
    if not endpoint:
        return {
            "id": task["id"],
            "node": task["node"],
            "model": task["model"],
            "specialty": task["specialty"],
            "sub_prompt": task["prompt"],
            "output": "",
            "latency_ms": 0.0,
            "status": "skipped_no_endpoint",
        }
    url = endpoint if endpoint.endswith("/chat/completions") else f"{endpoint}/v1/chat/completions"
    payload = json.dumps({
        "model": task["model"],
        "messages": [
            {"role": "system", "content": f"You are a specialist worker ({task['specialty']}). Reply concisely under {max_tokens} tokens."},
            {"role": "user", "content": task["prompt"]},
        ],
        "max_tokens": max_tokens,
        "temperature": 0.2,
    }).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        choices = data.get("choices") or []
        content = ""
        if choices and isinstance(choices[0], dict):
            content = str((choices[0].get("message") or {}).get("content") or "")
        return {
            "id": task["id"],
            "node": task["node"],
            "model": task["model"],
            "specialty": task["specialty"],
            "sub_prompt": task["prompt"],
            "output": content.strip(),
            "latency_ms": round((time.monotonic() - t0) * 1000.0, 1),
            "status": "ok",
        }
    except (urllib.error.URLError, TimeoutError, Exception) as exc:
        return {
            "id": task["id"],
            "node": task["node"],
            "model": task["model"],
            "specialty": task["specialty"],
            "sub_prompt": task["prompt"],
            "output": "",
            "error": str(exc),
            "latency_ms": round((time.monotonic() - t0) * 1000.0, 1),
            "status": "error_fallback_needed",
        }


def synthesize_swarm_outputs(original_prompt: str, results: list[dict[str, Any]]) -> dict[str, Any]:
    ok_results = [r for r in results if r.get("status") == "ok" and r.get("output")]
    dropped = [r for r in results if r.get("status") != "ok"]
    blocks = []
    for r in ok_results:
        blocks.append(
            f"[{r['id']} | {r['specialty']} | {r['node']} ({r['model']}) | {r['latency_ms']} ms]\n{r['output']}"
        )
    joined = "\n\n".join(blocks)
    synthesis_prompt = (
        f"Original user prompt:\n{original_prompt}\n\n"
        f"Specialist node outputs:\n{joined or '(no remote outputs returned — answer directly)'}\n\n"
        "Combine these into one clear, accurate, non-redundant final answer. Note any conflicting claims."
    )
    return {
        "ok": True,
        "completed_count": len(ok_results),
        "fallback_count": len(dropped),
        "synthesis_prompt": synthesis_prompt,
        "worker_trace": results,
    }


def execute_swarm(prompt: str, nodes: list[dict[str, Any]] | None = None, preferred_mode: str = "swarm") -> dict[str, Any]:
    plan = build_plan(prompt, nodes=nodes, preferred_mode=preferred_mode)
    if not plan.get("use_swarm"):
        return {**plan, "results": [], "synthesis": None}
    cfg = get_swarm_config()
    max_tokens = int(cfg["worker_max_tokens"])
    timeout_s = float(cfg["worker_timeout_s"])
    tasks = plan["subtasks"]
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, len(tasks))) as pool:
        results = list(pool.map(lambda t: _call_worker_http(t, max_tokens, timeout_s), tasks))
    for r in results:
        workload_tracker.record_workload(
            node=r.get("node", "unknown"),
            model=r.get("model", "unknown"),
            task_label=r.get("sub_prompt", prompt),
            mode="swarm",
            specialty=r.get("specialty", "general"),
            input_tokens=token_optimizer.estimate_tokens(r.get("sub_prompt", "")),
            output_tokens=token_optimizer.estimate_tokens(r.get("output", "")),
            latency_ms=float(r.get("latency_ms") or 0.0),
            status=r.get("status", "ok"),
        )
    synthesis = synthesize_swarm_outputs(prompt, results)
    return {
        "ok": True,
        "mode": "swarm",
        "use_swarm": True,
        "reason": plan["reason"],
        "registry": plan["registry"],
        "subtasks": tasks,
        "results": results,
        "synthesis": synthesis,
    }
