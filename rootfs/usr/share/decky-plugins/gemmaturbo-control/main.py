import asyncio
import json
import pwd
import subprocess


def _resolve_uid1000():
    try:
        pw = pwd.getpwuid(1000)
        return pw.pw_name, pw.pw_dir
    except KeyError:
        return "thor", "/var/home/thor"


def _user_env():
    user, home = _resolve_uid1000()
    return user, {
        "HOME": home,
        "XDG_RUNTIME_DIR": "/run/user/1000",
        "DBUS_SESSION_BUS_ADDRESS": "unix:path=/run/user/1000/bus",
        "PATH": f"/usr/bin:/usr/local/bin:{home}/.local/bin",
    }


def _run_as_uid1000(args):
    user, env_map = _user_env()
    cmd = ["sudo", "-u", user, "env"] + [f"{k}={v}" for k, v in env_map.items()] + args
    return subprocess.run(cmd, capture_output=True, text=True, timeout=8, check=False)


class Plugin:
    async def get_status(self):
        def _do():
            r = _run_as_uid1000(["/usr/bin/gemmaturbo-hw", "telemetry"])
            try:
                return json.loads(r.stdout)
            except Exception:
                return {"error": r.stderr.strip() or "telemetry unavailable"}
        return await asyncio.to_thread(_do)

    async def set_mode(self, mode: str):
        if mode not in ("workstation", "accelerator", "gaming"):
            return {"ok": False}
        await asyncio.to_thread(_run_as_uid1000, ["/usr/bin/gemmaturbo-ctl", mode])
        return await self.get_status()

    async def set_vulkan(self, enabled: bool):
        await asyncio.to_thread(_run_as_uid1000, ["/usr/bin/gemmaturbo-ctl", "vulkan", "on" if enabled else "off"])
        return await self.get_status()

    async def set_rgb(self, state: str):
        await asyncio.to_thread(_run_as_uid1000, ["/usr/bin/gemmaturbo-ctl", "rgb", state])
        return await self.get_status()

    async def set_offline(self, enabled: bool):
        await asyncio.to_thread(_run_as_uid1000, ["/usr/bin/gemmaturbo-ctl", "offline", "on" if enabled else "off"])
        return await self.get_status()

    async def set_lid_guard(self, enabled: bool):
        await asyncio.to_thread(_run_as_uid1000, ["/usr/bin/gemmaturbo-ctl", "lid-guard", "on" if enabled else "off"])
        return await self.get_status()

    async def set_brightness(self, target: str, percent: int):
        if target not in ("top", "bottom", "both"):
            return {"ok": False}
        pct = max(0, min(100, int(percent)))
        await asyncio.to_thread(_run_as_uid1000, ["/usr/bin/gemmaturbo-hw", "brightness", target, str(pct)])
        return await self.get_status()

    async def set_volume(self, percent: int):
        pct = max(0, min(100, int(percent)))
        await asyncio.to_thread(_run_as_uid1000, ["/usr/bin/gemmaturbo-hw", "volume", str(pct)])
        return await self.get_status()

    async def toggle_mute(self):
        await asyncio.to_thread(_run_as_uid1000, ["/usr/bin/gemmaturbo-hw", "volume", "toggle"])
        return await self.get_status()

    async def launch_bottom_deck(self):
        def _do():
            user, env_map = _user_env()
            cmd = ["sudo", "-u", user, "env"] + [f"{k}={v}" for k, v in env_map.items()] + ["/usr/bin/gemmaturbo-ctl", "bottom-deck"]
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return {"ok": True}
        return await asyncio.to_thread(_do)

async def turbo_ram(self):
    def _do():
        r = _run_as_uid1000(["/usr/bin/gemmaturbo-ram-turbo", "gaming"])
        try:
            return json.loads(r.stdout)
        except Exception:
            return {"ok": False, "error": r.stderr.strip() or "turbo failed"}
    res = await asyncio.to_thread(_do)
    st = await self.get_status()
    if isinstance(st, dict):
        st["turbo_result"] = res
    return st
