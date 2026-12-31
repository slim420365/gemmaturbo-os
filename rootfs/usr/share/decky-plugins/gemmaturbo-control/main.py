import asyncio
import json
import subprocess

USER_ENV = {
    "HOME": "/var/home/armada",
    "XDG_RUNTIME_DIR": "/run/user/1000",
    "DBUS_SESSION_BUS_ADDRESS": "unix:path=/run/user/1000/bus",
    "PATH": "/usr/bin:/usr/local/bin:/var/home/armada/.local/bin",
}


def _run_as_armada(args):
    cmd = ["sudo", "-u", "armada", "env"] + [f"{k}={v}" for k, v in USER_ENV.items()] + args
    return subprocess.run(cmd, capture_output=True, text=True, timeout=8, check=False)


class Plugin:
    async def get_status(self):
        def _do():
            r = _run_as_armada(["/usr/bin/gemmaturbo-hw", "telemetry"])
            try:
                return json.loads(r.stdout)
            except Exception:
                return {"error": r.stderr.strip() or "telemetry unavailable"}
        return await asyncio.to_thread(_do)

    async def set_mode(self, mode: str):
        if mode not in ("workstation", "accelerator", "gaming"):
            return {"ok": False}
        await asyncio.to_thread(_run_as_armada, ["/usr/bin/gemmaturbo-ctl", mode])
        return await self.get_status()

    async def set_vulkan(self, enabled: bool):
        await asyncio.to_thread(_run_as_armada, ["/usr/bin/gemmaturbo-ctl", "vulkan", "on" if enabled else "off"])
        return await self.get_status()

    async def set_rgb(self, state: str):
        await asyncio.to_thread(_run_as_armada, ["/usr/bin/gemmaturbo-ctl", "rgb", state])
        return await self.get_status()

    async def set_lid_guard(self, enabled: bool):
        await asyncio.to_thread(_run_as_armada, ["/usr/bin/gemmaturbo-ctl", "lid-guard", "on" if enabled else "off"])
        return await self.get_status()

    async def launch_bottom_deck(self):
        def _do():
            cmd = ["sudo", "-u", "armada", "env"] + [f"{k}={v}" for k, v in USER_ENV.items()] + ["/usr/bin/gemmaturbo-ctl", "bottom-deck"]
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return {"ok": True}
        return await asyncio.to_thread(_do)
