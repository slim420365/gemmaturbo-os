"""Zero-command OS firewall helper for Gemma Studio LAN & USB-C device pairing (v12.3.4).

Ensures ports 8420/tcp (Gemma Studio API), 8421/tcp (Mesh Node), and 48420/udp
(LAN Discovery Beacon) are open on firewalld (Fedora/Bazzite/RHEL/openSUSE),
ufw (Ubuntu/Debian), or Windows Defender Firewall — working natively in both
Desktop Mode (pkexec) AND Bazzite / SteamOS Game Mode / Gamescope (in-app sudo -S
password unlock, zero 60-second hangs and zero terminal commands).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

REQUIRED_PORTS: tuple[str, ...] = ("8420/tcp", "8421/tcp", "48420/udp")

def _stamp_path() -> Path:
    base = Path(os.environ.get("GEMMA_STUDIO_DATA_DIR") or (Path.home() / ".local" / "share" / "gemma-studio"))
    return base / ".firewall_ports_v1.json"


def _has_verified_stamp(firewall_name: str) -> bool:
    try:
        p = _stamp_path()
        if not p.is_file():
            return False
        data = json.loads(p.read_text(encoding="utf-8"))
        ports = set(data.get("ports") or [])
        return data.get("firewall") == firewall_name and set(REQUIRED_PORTS).issubset(ports)
    except Exception:
        return False


def _write_verified_stamp(firewall_name: str) -> None:
    try:
        p = _stamp_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            json.dumps({"firewall": firewall_name, "ports": list(REQUIRED_PORTS), "configured": True}, indent=2),
            encoding="utf-8",
        )
    except Exception:
        pass


def _firewalld_zones_have_ports() -> bool:
    """Check world-readable /etc/firewalld/zones/*.xml without needing root or polkit."""
    zones_dir = Path("/etc/firewalld/zones")
    if not zones_dir.is_dir():
        return False
    try:
        combined = ""
        for xml_file in zones_dir.glob("*.xml"):
            try:
                combined += xml_file.read_text(encoding="utf-8", errors="ignore") + "\n"
            except Exception:
                continue
        if not combined:
            return False
        return (
            'port="8420"' in combined
            and 'port="48420"' in combined
        )
    except Exception:
        return False


def _run(cmd: list[str], timeout: float = 10.0, stdin_text: str | None = None) -> tuple[int, str, str]:
    try:
        r = subprocess.run(
            cmd,
            input=stdin_text,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return r.returncode, (r.stdout or "").strip(), (r.stderr or "").strip()
    except Exception as exc:
        return 1, "", str(exc)


def _has_gui_session() -> bool:
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def _is_game_mode() -> bool:
    """Detect SteamOS / Bazzite Game Mode (Gamescope), where no desktop Polkit GUI agent runs."""
    desktop = (os.environ.get("XDG_CURRENT_DESKTOP") or "").lower()
    session = (os.environ.get("DESKTOP_SESSION") or "").lower()
    if "gamescope" in desktop or "gamescope" in session:
        return True
    if os.environ.get("GAMESCOPE_WAYLAND_DISPLAY") or os.environ.get("SteamGamepadUI") == "1":
        return True
    return False


def _has_polkit_agent() -> bool:
    """Verify a graphical Polkit authentication agent is actually running before invoking pkexec."""
    if _is_game_mode():
        return False
    if not _has_gui_session():
        return False
    # GNOME Shell embeds its own polkit agent; KDE/XFCE/LXQt/MATE run standalone agents.
    desktop = (os.environ.get("XDG_CURRENT_DESKTOP") or "").lower()
    if "gnome" in desktop:
        rc_g, _, _ = _run(["pgrep", "-x", "gnome-shell"], timeout=2.0)
        if rc_g == 0:
            return True
    rc, _, _ = _run(
        ["pgrep", "-f", "polkit-.*agent|lxpolkit|mate-polkit|xfce-polkit|pantheon-agent-polkit|hyprpolkitagent"],
        timeout=2.0,
    )
    return rc == 0


def get_firewall_status() -> dict[str, Any]:
    """Read-only check of whether the OS firewall is blocking Gemma LAN pairing ports."""
    in_game_mode = _is_game_mode()
    if sys.platform.startswith("linux"):
        if shutil.which("firewall-cmd"):
            rc, out, _ = _run(["firewall-cmd", "--state"], timeout=4.0)
            if rc == 0 and "running" in out.lower():
                if _firewalld_zones_have_ports() or _has_verified_stamp("firewalld"):
                    missing = []
                else:
                    rc_p, out_p, _ = _run(["firewall-cmd", "--list-ports"], timeout=4.0)
                    open_ports = set(out_p.split()) if rc_p == 0 else set()
                    missing = [p for p in REQUIRED_PORTS if p not in open_ports]
                    if missing and rc_p != 0:
                        still_missing = []
                        for p in missing:
                            qrc, qout, _ = _run(["firewall-cmd", f"--query-port={p}"], timeout=3.0)
                            if not (qrc == 0 and "yes" in qout.lower()):
                                still_missing.append(p)
                        missing = still_missing
                return {
                    "firewall": "firewalld",
                    "active": True,
                    "open": len(missing) == 0,
                    "missing_ports": missing,
                    "required_ports": list(REQUIRED_PORTS),
                    "in_game_mode": in_game_mode,
                    "has_polkit_agent": _has_polkit_agent(),
                    "can_auto_fix": bool(
                        os.geteuid() == 0
                        or shutil.which("pkexec")
                        or shutil.which("sudo")
                    ),
                }
        if shutil.which("ufw"):
            rc, out, _ = _run(["systemctl", "is-active", "ufw"], timeout=3.0)
            if rc == 0 and out.strip() == "active":
                if _has_verified_stamp("ufw"):
                    rc_s, missing = 0, []
                else:
                    rc_s, out_s, _ = _run(["ufw", "status"], timeout=4.0)
                    missing = [p for p in REQUIRED_PORTS if p not in out_s] if rc_s == 0 else list(REQUIRED_PORTS)
                return {
                    "firewall": "ufw",
                    "active": True,
                    "open": len(missing) == 0 if rc_s == 0 else False,
                    "missing_ports": missing,
                    "required_ports": list(REQUIRED_PORTS),
                    "in_game_mode": in_game_mode,
                    "has_polkit_agent": _has_polkit_agent(),
                    "can_auto_fix": bool(
                        os.geteuid() == 0
                        or shutil.which("pkexec")
                        or shutil.which("sudo")
                    ),
                }
        return {
            "firewall": "none",
            "active": False,
            "open": True,
            "missing_ports": [],
            "required_ports": list(REQUIRED_PORTS),
            "in_game_mode": in_game_mode,
            "has_polkit_agent": _has_polkit_agent(),
            "can_auto_fix": False,
        }

    if sys.platform == "win32":
        rc, out, _ = _run(
            ["netsh", "advfirewall", "firewall", "show", "rule", "name=Gemma Studio LAN"],
            timeout=5.0,
        )
        is_open = rc == 0 and "Gemma Studio LAN" in out
        return {
            "firewall": "windows-defender",
            "active": True,
            "open": is_open,
            "missing_ports": [] if is_open else list(REQUIRED_PORTS),
            "required_ports": list(REQUIRED_PORTS),
            "in_game_mode": False,
            "has_polkit_agent": True,
            "can_auto_fix": True,
        }

    return {
        "firewall": "none",
        "active": False,
        "open": True,
        "missing_ports": [],
        "required_ports": list(REQUIRED_PORTS),
        "in_game_mode": False,
        "has_polkit_agent": False,
        "can_auto_fix": False,
    }


def _elevate_linux_shell(
    script: str,
    *,
    allow_gui_prompt: bool = True,
    sudo_password: str | None = None,
) -> tuple[int, str, str, bool]:
    """Run a single combined shell command with the least intrusive elevation available.
    Returns (rc, stdout, stderr, needs_password).
    """
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        rc, out, err = _run(["sh", "-c", script], timeout=25.0)
        return rc, out, err, False

    if sudo_password is not None and sudo_password != "" and shutil.which("sudo"):
        rc, out, err = _run(
            ["sudo", "-S", "-k", "-p", "", "sh", "-c", script],
            timeout=25.0,
            stdin_text=sudo_password + "\n",
        )
        wrong_pw = rc != 0 and ("incorrect password" in err.lower() or "sorry, try again" in err.lower() or "authentication failure" in err.lower())
        return rc, out, err, wrong_pw

    if shutil.which("sudo"):
        rc_n, _, _ = _run(["sudo", "-n", "true"], timeout=3.0)
        if rc_n == 0:
            rc, out, err = _run(["sudo", "-n", "sh", "-c", script], timeout=25.0)
            return rc, out, err, False

    if allow_gui_prompt and _has_polkit_agent() and shutil.which("pkexec"):
        rc, out, err = _run(["pkexec", "sh", "-c", script], timeout=45.0)
        return rc, out, err, False

    if sys.stdin.isatty() and shutil.which("sudo"):
        rc, out, err = _run(["sudo", "sh", "-c", script], timeout=60.0)
        return rc, out, err, False

    # Game Mode / Gamescope or no polkit agent: return immediately so UI shows inline password prompt!
    return 126, "", "Game Mode / no desktop password popup detected — enter your Linux password below to open LAN pairing ports.", True


def ensure_firewall_open(
    *,
    allow_gui_prompt: bool = True,
    sudo_password: str | None = None,
) -> dict[str, Any]:
    """Automatically open Gemma Studio LAN pairing ports if the OS firewall is blocking them."""
    status = get_firewall_status()
    if status.get("open") or not status.get("active"):
        return {
            "ok": True,
            "changed": False,
            "needs_password": False,
            "message": "LAN pairing ports (8420/tcp, 8421/tcp, 48420/udp) are already open.",
            "status": status,
        }

    fw = status.get("firewall")
    if fw == "firewalld":
        add_flags = " ".join(f"--add-port={p}" for p in REQUIRED_PORTS)
        cmd = (
            f"firewall-cmd {add_flags} --permanent && "
            f"firewall-cmd {add_flags} && "
            f"firewall-cmd --reload"
        )
        rc, out, err, needs_pw = _elevate_linux_shell(
            cmd, allow_gui_prompt=allow_gui_prompt, sudo_password=sudo_password
        )
        after = get_firewall_status()
        if rc == 0 or after.get("open"):
            _write_verified_stamp("firewalld")
            after = get_firewall_status()
            return {
                "ok": True,
                "changed": True,
                "needs_password": False,
                "message": "Opened firewalld ports 8420/tcp, 8421/tcp, and 48420/udp permanently.",
                "status": after,
            }
        return {
            "ok": False,
            "changed": False,
            "needs_password": needs_pw or status.get("in_game_mode", False),
            "wrong_password": bool(sudo_password and needs_pw),
            "in_game_mode": bool(status.get("in_game_mode")),
            "message": "Incorrect password — please try again." if (sudo_password and needs_pw) else (err or out or "Firewall unlock was cancelled or declined."),
            "status": after,
        }

    if fw == "ufw":
        rules = " && ".join(f"ufw allow {p}" for p in REQUIRED_PORTS)
        rc, out, err, needs_pw = _elevate_linux_shell(
            rules, allow_gui_prompt=allow_gui_prompt, sudo_password=sudo_password
        )
        after = get_firewall_status()
        if rc == 0 or after.get("open"):
            _write_verified_stamp("ufw")
            after = get_firewall_status()
            return {
                "ok": True,
                "changed": True,
                "needs_password": False,
                "message": "Opened UFW ports 8420/tcp, 8421/tcp, and 48420/udp.",
                "status": after,
            }
        return {
            "ok": False,
            "changed": False,
            "needs_password": needs_pw or status.get("in_game_mode", False),
            "wrong_password": bool(sudo_password and needs_pw),
            "in_game_mode": bool(status.get("in_game_mode")),
            "message": "Incorrect password — please try again." if (sudo_password and needs_pw) else (err or out or "UFW unlock was cancelled or declined."),
            "status": after,
        }

    if fw == "windows-defender":
        ps = (
            "netsh advfirewall firewall add rule name=\"Gemma Studio LAN\" dir=in action=allow protocol=TCP localport=8420,8421; "
            "netsh advfirewall firewall add rule name=\"Gemma Studio Discovery\" dir=in action=allow protocol=UDP localport=48420"
        )
        rc, out, err = _run(
            ["powershell", "-NoProfile", "-Command", f"Start-Process cmd -ArgumentList '/c {ps}' -Verb RunAs -Wait"],
            timeout=30.0,
        )
        after = get_firewall_status()
        return {
            "ok": rc == 0 or bool(after.get("open")),
            "changed": rc == 0,
            "needs_password": False,
            "message": "Configured Windows Defender Firewall for Gemma Studio LAN pairing." if rc == 0 else (err or "Windows Firewall elevation declined."),
            "status": after,
        }

    return {"ok": True, "changed": False, "needs_password": False, "message": "No active host firewall detected.", "status": status}


if __name__ == "__main__":
    if "--status" in sys.argv:
        print(json.dumps(get_firewall_status(), indent=2))
        sys.exit(0)
    if "--apply" in sys.argv:
        res = ensure_firewall_open(allow_gui_prompt="--no-gui" not in sys.argv)
        if res.get("ok"):
            print(f"[OK] {res.get('message')}")
            sys.exit(0)
        print(f"[INFO] {res.get('message')} — open Gemma Studio and click 'Allow LAN Pairing Now' to unlock.")
        sys.exit(0)
    print(json.dumps(get_firewall_status(), indent=2))
