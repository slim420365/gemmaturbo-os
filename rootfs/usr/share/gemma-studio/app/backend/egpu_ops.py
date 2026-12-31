"""Gemma Studio v10.5.2 — eGPU + Mesh Performance Module (#1-#5):
1. Hotplug eGPU detection & auto-profile swap recommendation
2. VRAM-weighted asymmetric layer splitting (llama.cpp tensor_split)
3. Fast-lane guardrail (keep slow 4-8 GB nodes out of eGPU RPC chain)
4. Auto-pick compute backend (CUDA / ROCm / Vulkan / Metal / CPU)
5. Pre-flight safe undock / VRAM unload helper
"""
from __future__ import annotations

import json
import pathlib
import platform
import shutil
import subprocess
import urllib.request
from typing import Any


def detect_egpus() -> dict[str, Any]:
    """#1 Detect GPUs and likely removable/eGPU enclosures (Linux primary, macOS/Windows fallbacks)."""
    sys_name = platform.system().lower()
    gpus: list[dict[str, Any]] = []

    if sys_name == "linux":
        drm = pathlib.Path("/sys/class/drm")
        if drm.is_dir():
            for card in sorted(drm.glob("card[0-9]*")):
                dev = card / "device"
                if not dev.is_dir():
                    continue
                vendor = ""
                try:
                    vendor = (dev / "vendor").read_text(encoding="utf-8").strip().lower()
                except Exception:
                    pass
                driver = ""
                uevent = dev / "uevent"
                if uevent.is_file():
                    for line in uevent.read_text(encoding="utf-8", errors="ignore").splitlines():
                        if line.startswith("DRIVER="):
                            driver = line.split("=", 1)[1].strip()
                # Heuristic: removable flag or thunderbolt path ancestor indicates eGPU
                resolved = str(dev.resolve()).lower()
                is_external = ("thunderbolt" in resolved) or ("usb4" in resolved)
                try:
                    rem_p = dev / "removable"
                    if rem_p.is_file() and rem_p.read_text(encoding="utf-8").strip() in ("1", "removable"):
                        is_external = True
                except Exception:
                    pass
                gpus.append({
                    "card": card.name,
                    "vendor_id": vendor,
                    "driver": driver or "unknown",
                    "external_egpu": is_external,
                    "os": "linux",
                })
    elif sys_name == "darwin" and shutil.which("system_profiler"):
        try:
            raw = subprocess.check_output(
                ["system_profiler", "SPDisplaysDataType", "-json"],
                text=True, stderr=subprocess.DEVNULL, timeout=4,
            )
            data = json.loads(raw)
            for item in data.get("SPDisplaysDataType") or []:
                name = str(item.get("sppci_model") or "GPU")
                bus = str(item.get("sppci_bus") or "").lower()
                gpus.append({
                    "card": name,
                    "vendor_id": str(item.get("spdisplays_vendor") or ""),
                    "driver": "metal",
                    "external_egpu": ("external" in bus) or ("thunderbolt" in bus),
                    "os": "darwin",
                })
        except Exception:
            pass
    elif sys_name == "windows" and (shutil.which("pwsh") or shutil.which("powershell")):
        ps = shutil.which("pwsh") or shutil.which("powershell")
        try:
            raw = subprocess.check_output(
                [ps, "-NoProfile", "-Command",
                 "Get-CimInstance Win32_VideoController | Select-Object Name,AdapterCompatibility,PNPDeviceID | ConvertTo-Json -Compress"],
                text=True, stderr=subprocess.DEVNULL, timeout=5,
            ).strip()
            if raw:
                parsed = json.loads(raw)
                items = parsed if isinstance(parsed, list) else [parsed]
                for it in items:
                    pnp = str(it.get("PNPDeviceID") or "").lower()
                    gpus.append({
                        "card": str(it.get("Name") or "GPU"),
                        "vendor_id": str(it.get("AdapterCompatibility") or ""),
                        "driver": "windows-wddm",
                        "external_egpu": ("thunderbolt" in pnp) or ("usb4" in pnp),
                        "os": "windows",
                    })
        except Exception:
            pass

    egpu_present = any(g.get("external_egpu") for g in gpus)
    rec_profile = "Docked eGPU Stack" if egpu_present else "Solo Laptop"
    return {
        "ok": True,
        "os": platform.system(),
        "gpu_count": len(gpus),
        "egpu_detected": egpu_present,
        "recommended_profile": rec_profile,
        "gpus": gpus,
    }


def compute_vram_weighted_split(total_layers: int = 32, nodes: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """#2 Pack hottest layers (70-90%) onto eGPU/highest-VRAM node, pushing overflow only to fast wired peers."""
    layers = max(1, int(total_layers or 32))
    pool = nodes or []
    fast_nodes, helper_nodes = filter_fast_lane_nodes(pool)["fast_lane"], filter_fast_lane_nodes(pool)["background_helpers"]
    if not fast_nodes:
        return {
            "ok": True,
            "total_layers": layers,
            "tensor_split": "",
            "assignments": [],
            "background_helpers": [n.get("name", "helper") for n in helper_nodes],
            "note": "No fast-lane nodes provided; run locally with default backend.",
        }

    # Weight eGPU/VRAM heavily so hottest layers stay inside local/eGPU VRAM
    weights = []
    for n in fast_nodes:
        vram = float(n.get("vram_gb") or 0.0)
        ram = float(n.get("ram_gb") or 0.0)
        is_egpu = bool(n.get("is_egpu", False))
        w = (vram * (2.2 if is_egpu else 1.5)) if vram > 0 else (ram * 0.4)
        weights.append(max(0.5, w))

    w_sum = sum(weights)
    raw_shares = [w / w_sum for w in weights]
    assigned = [max(1, int(round(s * layers))) for s in raw_shares]
    diff = layers - sum(assigned)
    if assigned:
        assigned[0] = max(1, assigned[0] + diff)

    out = []
    for n, share, lyr in zip(fast_nodes, raw_shares, assigned):
        out.append({
            "name": str(n.get("name") or "node"),
            "is_egpu": bool(n.get("is_egpu", False)),
            "share_pct": round(share * 100.0, 1),
            "layers": lyr,
        })

    ts_str = ",".join(f"{round(s, 2):.2f}" for s in raw_shares)
    return {
        "ok": True,
        "total_layers": layers,
        "tensor_split": ts_str,
        "llama_cpp_flags": f"-ngl 99 --tensor-split {ts_str} -fa",
        "assignments": out,
        "background_helpers": [str(n.get("name") or "helper") for n in helper_nodes],
    }


def filter_fast_lane_nodes(nodes: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """#3 Keep weak 4-8 GB Wi-Fi / e-waste nodes out of the eGPU's main token-generation RPC chain."""
    fast_lane: list[dict[str, Any]] = []
    bg_helpers: list[dict[str, Any]] = []
    for n in (nodes or []):
        vram = float(n.get("vram_gb") or 0.0)
        ram = float(n.get("ram_gb") or 0.0)
        is_egpu = bool(n.get("is_egpu", False))
        has_gpu = bool(n.get("has_gpu", False)) or vram > 0 or is_egpu
        link = str(n.get("link_type") or "").lower()
        slow_link = link in ("wifi", "tailscale")
        if has_gpu or (ram >= 12.0 and not slow_link):
            fast_lane.append(n)
        else:
            bg_helpers.append(n)
    return {
        "ok": True,
        "fast_lane": fast_lane,
        "background_helpers": bg_helpers,
        "guardrail_active": len(bg_helpers) > 0,
    }


def recommend_compute_backend() -> dict[str, Any]:
    """#4 Auto-pick fastest available GPU compute backend: CUDA > ROCm > Vulkan > Metal > CPU."""
    sys_name = platform.system().lower()
    available = {
        "cuda": bool(shutil.which("nvidia-smi") or shutil.which("nvcc")),
        "rocm": bool(shutil.which("rocminfo") or shutil.which("hipcc")),
        "vulkan": bool(shutil.which("vulkaninfo")),
        "metal": (sys_name == "darwin"),
    }
    if available["cuda"]:
        pick, reason = "cuda", "NVIDIA CUDA toolkit/driver detected (fastest for RTX/GTX eGPUs)."
    elif available["rocm"]:
        pick, reason = "rocm", "AMD ROCm/HIP runtime detected (fastest for Radeon eGPUs)."
    elif available["vulkan"]:
        pick, reason = "vulkan", "Vulkan runtime detected (best cross-vendor eGPU compatibility)."
    elif available["metal"]:
        pick, reason = "metal", "Apple Metal available on macOS."
    else:
        pick, reason = "cpu", "No GPU runtime binary found; falling back cleanly to CPU."
    return {"ok": True, "recommended": pick, "reason": reason, "detected": available}


def safe_undock_egpu(ollama_base: str = "http://127.0.0.1:11434") -> dict[str, Any]:
    """#5 Unload active models from GPU/eGPU VRAM so Thunderbolt/USB4/OCuLink cable can be unplugged safely."""
    unloaded: list[str] = []
    errors: list[str] = []
    base = ollama_base.rstrip("/")
    try:
        with urllib.request.urlopen(f"{base}/api/ps", timeout=2.5) as resp:
            ps_data = json.loads(resp.read().decode("utf-8"))
        for m in ps_data.get("models") or []:
            name = str(m.get("name") or "")
            if not name:
                continue
            body = json.dumps({"model": name, "keep_alive": 0}).encode("utf-8")
            req = urllib.request.Request(
                f"{base}/api/generate", data=body, headers={"Content-Type": "application/json"}, method="POST"
            )
            try:
                with urllib.request.urlopen(req, timeout=4.0) as r2:
                    r2.read()
                unloaded.append(name)
            except Exception as exc:
                errors.append(f"{name}: {str(exc)[:80]}")
    except Exception as exc:
        return {
            "ok": True,
            "safe_to_disconnect": True,
            "unloaded_models": [],
            "note": f"No active Ollama VRAM models detected ({str(exc)[:80]}). Safe to disconnect.",
        }
    return {
        "ok": len(errors) == 0,
        "safe_to_disconnect": len(errors) == 0,
        "unloaded_models": unloaded,
        "errors": errors,
        "note": "VRAM cleared. You can safely disconnect the eGPU cable." if not errors else "Some models failed to unload.",
    }
