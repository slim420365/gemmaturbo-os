"""Live hardware auto-recognizer, native eGPU (AMD ROCm/Vulkan + NVIDIA CUDA) detector, and Ollama calibrator."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any


def _detect_drm_amd_gpu() -> dict[str, Any] | None:
    """Detect AMD discrete/eGPU natively via Linux DRM sysfs (works immediately on Fedora when RX 7800 XT eGPU is plugged in)."""
    drm_root = Path("/sys/class/drm")
    if not drm_root.exists():
        return None
    best: dict[str, Any] | None = None
    for card in sorted(drm_root.glob("card[0-9]*")):
        if "-" in card.name:
            continue
        dev = card / "device"
        vendor_p = dev / "vendor"
        vram_p = dev / "mem_info_vram_total"
        if not vendor_p.exists() or not vram_p.exists():
            continue
        try:
            vendor = vendor_p.read_text().strip().lower()
            if vendor != "0x1002":  # AMD / ATI
                continue
            vram_bytes = int(vram_p.read_text().strip())
            vram_gb = round(vram_bytes / (1024 ** 3), 1)
            if vram_gb < 2.0:
                continue
            # Check if connected via Thunderbolt/external PCIe bridge
            real_dev = str(dev.resolve()).lower()
            is_egpu = "thunderbolt" in real_dev or card.name != "card0"
            gpu_name = "AMD Radeon GPU"
            if shutil.which("lspci"):
                slot = dev.resolve().name
                out = subprocess.check_output(["lspci", "-s", slot], stderr=subprocess.DEVNULL, text=True, timeout=2).strip()
                if out and ":" in out:
                    gpu_name = out.split(":", 2)[-1].strip()
            cand = {
                "name": f"{gpu_name} ({'eGPU' if is_egpu else 'dGPU'})",
                "vram_gb": vram_gb,
                "backend": "rocm",
                "gpu_offload": vram_gb >= 4.0,
                "is_egpu": is_egpu,
            }
            if best is None or cand["vram_gb"] > best["vram_gb"]:
                best = cand
        except Exception:
            continue
    return best


def _detect_gpu() -> dict[str, Any]:
    """Detect discrete/eGPU (NVIDIA CUDA, AMD ROCm/sysfs eGPU) or fallback to CPU mode."""
    # 1. Native AMD DRM sysfs (catches Thunderbolt eGPU like RX 7800 XT 16GB immediately without extra tools)
    amd_sysfs = _detect_drm_amd_gpu()
    if amd_sysfs and amd_sysfs.get("gpu_offload"):
        return amd_sysfs

    # 2. NVIDIA proprietary driver (CUDA)
    if shutil.which("nvidia-smi"):
        try:
            out = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                stderr=subprocess.DEVNULL, text=True, timeout=2,
            ).strip()
            if out:
                name, mem_mb = [p.strip() for p in out.splitlines()[0].split(",")[:2]]
                vram_gb = round(float(mem_mb) / 1024.0, 1)
                return {"name": name, "vram_gb": vram_gb, "backend": "cuda", "gpu_offload": vram_gb >= 4.0, "is_egpu": False}
        except Exception:
            pass

    # 3. AMD ROCm CLI fallback
    if shutil.which("rocm-smi"):
        try:
            out = subprocess.check_output(["rocm-smi", "--showmeminfo", "vram"], stderr=subprocess.DEVNULL, text=True, timeout=2)
            m = re.search(r"Total Memory.*?:\s*(\d+)", out)
            vram_gb = round(int(m.group(1)) / (1024 ** 3), 1) if m else 0.0
            if vram_gb > 0:
                return {"name": "AMD ROCm GPU", "vram_gb": vram_gb, "backend": "rocm", "gpu_offload": vram_gb >= 4.0, "is_egpu": False}
        except Exception:
            pass

    # 4. Fallback: lspci (legacy or unsupported GPU -> CPU mode, eGPU ready when plugged in)
    if shutil.which("lspci"):
        try:
            out = subprocess.check_output(["lspci"], stderr=subprocess.DEVNULL, text=True, timeout=2)
            for line in out.splitlines():
                if any(k in line for k in ("VGA compatible controller", "3D controller", "Display controller")):
                    gpu_name = line.split(":", 2)[-1].strip()
                    is_nouveau = Path("/sys/module/nouveau").exists()
                    note = " (nouveau · CPU mode · eGPU ready)" if is_nouveau else " (CPU mode)"
                    return {"name": f"{gpu_name}{note}", "vram_gb": 0.0, "backend": "cpu", "gpu_offload": False, "is_egpu": False}
        except Exception:
            pass

    return {"name": "CPU Inference", "vram_gb": 0.0, "backend": "cpu", "gpu_offload": False, "is_egpu": False}


def detect_hardware() -> dict[str, Any]:
    """Scan live CPU cores/threads, RAM/swap, and GPU/eGPU VRAM on Linux, Windows, and macOS."""
    import platform as _plat
    logical_threads = os.cpu_count() or 4
    physical_cores = max(1, logical_threads // 2)

    cpu_model = _plat.processor() or "Unknown CPU"
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        text = cpuinfo.read_text(errors="ignore")
        m = re.search(r"model name\s*:\s*(.+)", text)
        if m:
            cpu_model = re.sub(r"\s+", " ", m.group(1).strip())
        core_ids = set(re.findall(r"core id\s*:\s*(\d+)", text))
        if core_ids:
            physical_cores = len(core_ids)
    elif os.name == "nt":
        try:
            out_cpu = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Processor).Name"],
                text=True, timeout=3, stderr=subprocess.DEVNULL
            ).strip()
            if out_cpu:
                cpu_model = out_cpu.splitlines()[0].strip()
        except Exception:
            pass
    elif _plat.system() == "Darwin":
        try:
            out_cpu = subprocess.check_output(
                ["sysctl", "-n", "machdep.cpu.brand_string"],
                text=True, timeout=2, stderr=subprocess.DEVNULL
            ).strip()
            if out_cpu:
                cpu_model = out_cpu
        except Exception:
            pass

    total_ram_gb, avail_ram_gb, swap_gb = 8.0, 4.0, 0.0
    meminfo = Path("/proc/meminfo")
    if meminfo.exists():
        kv: dict[str, int] = {}
        for line in meminfo.read_text(errors="ignore").splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[1].isdigit():
                kv[parts[0].rstrip(":")] = int(parts[1])
        if "MemTotal" in kv:
            total_ram_gb = round(kv["MemTotal"] / (1024 * 1024), 1)
        if "MemAvailable" in kv:
            avail_ram_gb = round(kv["MemAvailable"] / (1024 * 1024), 1)
        if "SwapTotal" in kv:
            swap_gb = round(kv["SwapTotal"] / (1024 * 1024), 1)
    elif os.name == "nt":
        try:
            import ctypes
            class _MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]
            st = _MEMORYSTATUSEX()
            st.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
                total_ram_gb = round(st.ullTotalPhys / (1024 ** 3), 1)
                avail_ram_gb = round(st.ullAvailPhys / (1024 ** 3), 1)
                swap_gb = max(0.0, round((st.ullTotalPageFile - st.ullTotalPhys) / (1024 ** 3), 1))
        except Exception:
            pass
    elif _plat.system() == "Darwin":
        try:
            mem_b = int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True, timeout=2).strip())
            total_ram_gb = round(mem_b / (1024 ** 3), 1)
            avail_ram_gb = round(total_ram_gb * 0.5, 1)
        except Exception:
            pass

    gpu = _detect_gpu()

    if physical_cores <= 2:
        rec_threads = max(1, physical_cores)
    elif physical_cores <= 4:
        rec_threads = physical_cores - 1
    else:
        rec_threads = max(4, physical_cores - 2)

    return {
        "cpu_model": cpu_model,
        "physical_cores": physical_cores,
        "logical_threads": logical_threads,
        "total_ram_gb": total_ram_gb,
        "avail_ram_gb": avail_ram_gb,
        "swap_gb": swap_gb,
        "gpu": gpu,
        "recommended_num_thread": rec_threads,
        "recommended_env": {
            "OLLAMA_MAX_LOADED_MODELS": "1",
            "OLLAMA_NUM_PARALLEL": "1",
            "OLLAMA_FLASH_ATTENTION": "1",
            "OLLAMA_KV_CACHE_TYPE": "q8_0",
            "OLLAMA_KEEP_ALIVE": "-1",
        },
    }


def _parse_param_billions(param_size: str, model_name: str) -> float:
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
    return 4.0


def resolve_compute_num_gpu(compute_mode: str, model_name: str, caps: dict[str, Any] | None, hw: dict[str, Any]) -> int | None:
    """Translate user compute_mode ('auto', 'gpu', 'hybrid', 'cpu') into Ollama's native `num_gpu` layer count."""
    mode = (compute_mode or "auto").strip().lower()
    gpu = hw.get("gpu") or {}
    has_gpu = bool(gpu.get("gpu_offload"))

    if mode == "cpu":
        return 0
    if mode == "gpu":
        return 999
    if mode == "hybrid":
        params_b = _parse_param_billions((caps or {}).get("parameter_size", ""), model_name)
        if params_b <= 2.5:
            return 12
        if params_b <= 5.5:
            return 18
        if params_b <= 14.0:
            return 24
        return 30
    # auto: offload all layers if eGPU/dGPU is connected, else CPU-only (0)
    return 999 if has_gpu else 0


def prescribe_model_options(
    model_name: str,
    caps: dict[str, Any] | None = None,
    hw: dict[str, Any] | None = None,
    compute_mode: str = "auto",
) -> dict[str, Any]:
    """Compute optimal Ollama runtime options for a specific Gemma model on detected hardware + compute_mode."""
    hw = hw or detect_hardware()
    caps = caps or {}
    gpu = hw.get("gpu") or {}
    ram_gb = float(hw.get("total_ram_gb") or 16.0)
    vram_gb = float(gpu.get("vram_gb") or 0.0)
    using_gpu = (compute_mode == "gpu") or (compute_mode in ("auto", "hybrid") and bool(gpu.get("gpu_offload")))
    effective_mem = max(ram_gb, vram_gb) if using_gpu else ram_gb
    num_thread = int(hw.get("recommended_num_thread") or 3)
    params_b = _parse_param_billions(caps.get("parameter_size", ""), model_name)
    model_max_ctx = int(caps.get("context_length") or 32768)

    if using_gpu and vram_gb >= 12.0:
        # eGPU / 16 GB VRAM (e.g. RX 7800 XT): massive batch + larger context!
        if params_b <= 5.5:
            rec_ctx, rec_batch = 32768, 512
        elif params_b <= 14.0:
            rec_ctx, rec_batch = 16384, 512
        else:
            rec_ctx, rec_batch = 8192, 256
    elif effective_mem <= 18.0:
        if params_b <= 2.5:
            rec_ctx, rec_batch = 8192, 512
        elif params_b <= 5.5:
            rec_ctx, rec_batch = 8192, 256
        elif params_b <= 13.0:
            rec_ctx, rec_batch = 4096, 128
        else:
            rec_ctx, rec_batch = 2048, 64
    elif effective_mem <= 36.0:
        rec_ctx, rec_batch = (16384, 512) if params_b <= 13.0 else (8192, 256)
    else:
        rec_ctx, rec_batch = 32768, 512

    rec_ctx = min(rec_ctx, model_max_ctx)
    num_gpu = resolve_compute_num_gpu(compute_mode, model_name, caps, hw)
    compute_label = (
        f"eGPU/GPU Offload ({vram_gb}GB)" if (num_gpu and num_gpu >= 999 and gpu.get("gpu_offload"))
        else (f"Hybrid ({num_gpu} GPU layers)" if (num_gpu and 0 < num_gpu < 999) else f"CPU ({num_thread}T)")
    )

    return {
        "options": {
            "num_thread": num_thread,
            "num_ctx": rec_ctx,
            "num_batch": rec_batch,
            "num_gpu": num_gpu,
            "temperature": 0.7,
            "top_p": 0.95,
            "top_k": 64,
            "repeat_penalty": 1.05,
            "num_predict": -1,
        },
        "keep_alive": -1,
        "compute_label": compute_label,
        "summary": f"{compute_label} · {rec_ctx // 1024}K ctx · batch {rec_batch} · {hw.get('total_ram_gb', 16)}GB RAM",
    }


def read_cpu_temp_c() -> float | None:
    """Read live CPU package temperature directly from Linux sysfs (zero subprocess overhead)."""
    temps: list[float] = []
    try:
        for p in Path("/sys/class/hwmon").glob("hwmon*/temp*_input"):
            name_p = p.parent / "name"
            driver = name_p.read_text(encoding="utf-8", errors="ignore").strip().lower() if name_p.exists() else ""
            if driver and not any(k in driver for k in ("coretemp", "k10temp", "zenpower", "acpitz", "cpu", "x86_pkg")):
                continue
            val = int(p.read_text(encoding="utf-8").strip()) / 1000.0
            if 15.0 <= val <= 115.0:
                temps.append(val)
    except Exception:
        pass
    if not temps:
        try:
            for p in Path("/sys/class/thermal").glob("thermal_zone*/temp"):
                val = int(p.read_text(encoding="utf-8").strip()) / 1000.0
                if 15.0 <= val <= 115.0:
                    temps.append(val)
        except Exception:
            pass
    return round(max(temps), 1) if temps else None
