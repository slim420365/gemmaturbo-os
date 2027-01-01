"""Gemma Studio v10.5.2 — Beginner-First Setup: UI Mode, Auto-Pick Model, Add-a-Device Cards & Cross-OS Firewall Helper."""
from __future__ import annotations

import json
import pathlib
import platform
import shutil
import socket
import subprocess
from typing import Any


_UI_MODE_FILE = pathlib.Path.home() / ".config" / "gemma-studio" / "ui_mode.json"


def get_ui_mode() -> dict[str, Any]:
    """Return persisted UI mode ('simple' or 'pro'). Defaults to 'pro' to preserve existing workflows."""
    mode = "pro"
    try:
        if _UI_MODE_FILE.is_file():
            data = json.loads(_UI_MODE_FILE.read_text(encoding="utf-8"))
            if data.get("mode") in ("simple", "pro"):
                mode = data["mode"]
    except Exception:
        pass
    return {"ok": True, "mode": mode}


def set_ui_mode(mode: str) -> dict[str, Any]:
    m = str(mode or "").strip().lower()
    if m not in ("simple", "pro"):
        return {"ok": False, "error": "mode must be 'simple' or 'pro'"}
    try:
        _UI_MODE_FILE.parent.mkdir(parents=True, exist_ok=True)
        _UI_MODE_FILE.write_text(json.dumps({"mode": m}, indent=2) + "\n", encoding="utf-8")
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:140]}
    return {"ok": True, "mode": m}


def _detect_ram_gb() -> float:
    sys_name = platform.system().lower()
    if sys_name == "linux":
        try:
            for line in pathlib.Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
                if line.startswith("MemTotal:"):
                    kb = int(line.split()[1])
                    return round(kb / (1024 * 1024), 1)
        except Exception:
            pass
    elif sys_name == "darwin":
        try:
            b = int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True, stderr=subprocess.DEVNULL, timeout=2).strip())
            return round(b / (1024 ** 3), 1)
        except Exception:
            pass
    elif sys_name == "windows" and (shutil.which("pwsh") or shutil.which("powershell")):
        ps = shutil.which("pwsh") or shutil.which("powershell")
        try:
            out = subprocess.check_output(
                [ps, "-NoProfile", "-Command", "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory"],
                text=True, stderr=subprocess.DEVNULL, timeout=4,
            ).strip()
            if out.isdigit():
                return round(int(out) / (1024 ** 3), 1)
        except Exception:
            pass
    return 8.0


def recommend_starter_models() -> dict[str, Any]:
    """#2 One-click model recommendation based on detected RAM & free disk space."""
    ram_gb = _detect_ram_gb()
    try:
        free_gb = round(shutil.disk_usage(pathlib.Path.home()).free / (1024 ** 3), 1)
    except Exception:
        free_gb = 20.0

    if ram_gb >= 24 and free_gb >= 20:
        fast = {"model": "gemma3:4b", "label": "Fast Everyday", "approx_gb": 3.3, "why": "Instant replies with plenty of memory headroom."}
        smart = {"model": "gemma3:12b", "label": "Smarter & Deeper", "approx_gb": 8.1, "why": "Great fit for 24+ GB RAM systems."}
    elif ram_gb >= 12 and free_gb >= 12:
        fast = {"model": "gemma3:4b", "label": "Fast Everyday", "approx_gb": 3.3, "why": "Best balance of speed and quality on 12-20 GB RAM."}
        smart = {"model": "gemma3:4b", "label": "Recommended Single Pick", "approx_gb": 3.3, "why": "Keeps desktop responsive without swapping."}
    else:
        fast = {"model": "gemma3:1b", "label": "Ultra-Light & Fast", "approx_gb": 0.9, "why": "Ideal for 4-8 GB laptops or older hardware."}
        smart = {"model": "gemma3:4b", "label": "Optional Upgrade", "approx_gb": 3.3, "why": "Usable on 8 GB RAM when few apps are open."}

    fast["pull_cmd"] = f"ollama pull {fast['model']}"
    smart["pull_cmd"] = f"ollama pull {smart['model']}"
    return {
        "ok": True,
        "ram_gb": ram_gb,
        "free_disk_gb": free_gb,
        "os": platform.system(),
        "fast_pick": fast,
        "smart_pick": smart,
    }


def _detect_local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def get_add_device_cards(host_ip: str = "", port: int = 8420) -> dict[str, Any]:
    """#3 Return 4 guided, OS-aware 'Add a Device' cards with copy-paste commands."""
    ip = str(host_ip or "").strip() or _detect_local_ip()
    url = f"http://{ip}:{port}"
    cards = [
        {
            "id": "phone_headset",
            "title": "Phone, Tablet or Headset",
            "badge": "Easiest · No Install",
            "steps": f"Open {url} in Safari, Chrome, or your headset browser and tap Add to Home Screen.",
            "command": url,
            "qr_url": f"/api/system/qr-svg?url={url}",
        },
        {
            "id": "wifi_pc",
            "title": "Second PC on Wi-Fi / LAN",
            "badge": "Linux · macOS · Windows",
            "steps": "Launch the node agent on the other PC using the matching OS launcher:",
            "command": f"python3 mesh-node/gemma_node_agent.py --join {ip}:{port} --code <6_DIGIT_CODE>",
            "os_cmds": {
                "linux": "bash mesh-node/Launch-Node-Linux.sh",
                "macos": "./mesh-node/Launch-Node-macOS.command",
                "windows": r"mesh-node\Launch-Node-Windows.bat",
            },
        },
        {
            "id": "direct_ethernet",
            "title": "Direct Ethernet Cable",
            "badge": "Lowest Latency · 10.88.0.0/24",
            "steps": "Connect two PCs directly with an Ethernet cable (no switch needed for 2 PCs):",
            "command": "sudo bash mesh-node/setup-direct-ethernet.sh host <IFACE> 10.88.0.1/24",
            "node_cmd": "sudo bash mesh-node/setup-direct-ethernet.sh node <IFACE> 10.88.0.2/24",
        },
        {
            "id": "ewaste_node",
            "title": "Old Closet PC / E-Waste Node",
            "badge": "Headless 4-8 GB Booster",
            "steps": "Use the text-only bootstrap to add retired hardware as a background helper node:",
            "command": f"bash mesh-node/setup-ewaste-node.sh {ip}:{port} <6_DIGIT_CODE>",
        },
    ]
    return {"ok": True, "host_ip": ip, "port": port, "url": url, "cards": cards}


def check_firewall_and_ports(ports: tuple[int, ...] = (8420, 8790)) -> dict[str, Any]:
    """#5 Cross-OS firewall & port status helper (Linux primary, macOS/Windows safe commands)."""
    sys_name = platform.system().lower()
    fw_name = "unknown"
    active = None
    open_ports: dict[str, bool | None] = {}
    commands: list[str] = []

    if sys_name == "linux":
        if shutil.which("firewall-cmd"):
            fw_name = "firewalld"
            try:
                st = subprocess.run(["firewall-cmd", "--state"], capture_output=True, text=True, timeout=3)
                active = ("running" in (st.stdout + st.stderr).lower())
                if active:
                    lst = subprocess.run(["firewall-cmd", "--list-ports"], capture_output=True, text=True, timeout=3).stdout
                    for p in ports:
                        is_open = f"{p}/tcp" in lst
                        open_ports[str(p)] = is_open
                        if not is_open:
                            commands.append(f"sudo firewall-cmd --add-port={p}/tcp --permanent && sudo firewall-cmd --reload")
            except Exception:
                pass
        elif shutil.which("ufw"):
            fw_name = "ufw"
            try:
                st = subprocess.run(["ufw", "status"], capture_output=True, text=True, timeout=3).stdout.lower()
                active = ("status: active" in st)
                if active:
                    for p in ports:
                        is_open = f"{p}" in st and "allow" in st
                        open_ports[str(p)] = is_open
                        if not is_open:
                            commands.append(f"sudo ufw allow {p}/tcp")
            except Exception:
                pass
        else:
            fw_name = "none-detected"
            active = False
    elif sys_name == "darwin":
        fw_name = "macOS Application Firewall"
        sf = "/usr/libexec/ApplicationFirewall/socketfilterfw"
        if pathlib.Path(sf).exists():
            try:
                out = subprocess.check_output([sf, "--getglobalstate"], text=True, stderr=subprocess.DEVNULL, timeout=2).lower()
                active = ("enabled" in out)
            except Exception:
                pass
        commands.append("System Settings -> Network -> Firewall -> allow Python / Gemma Studio for incoming LAN connections.")
    elif sys_name == "windows":
        fw_name = "Windows Defender Firewall"
        for p in ports:
            commands.append(f"netsh advfirewall firewall add rule name=\"Gemma Suite {p}\" dir=in action=allow protocol=TCP localport={p}")

    for p in ports:
        open_ports.setdefault(str(p), None)

    return {
        "ok": True,
        "os": platform.system(),
        "firewall": fw_name,
        "active": active,
        "ports": open_ports,
        "fix_commands": commands,
    }
