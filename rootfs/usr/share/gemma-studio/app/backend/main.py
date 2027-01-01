"""Gemma Studio — Fast, zero-overhead local FastAPI server for Ollama Gemma models."""

from __future__ import annotations

from . import action_agent
from . import pairing_backup

import asyncio
import gc
import json
import os
import re
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile, Body
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import advisor, integrations_gaming, integrations_mail, job_manager, db, gemini_cloud, hw_optimizer, integrations_apps, integrations_cad, integrations_gemini, integrations_google, backup_vault, folder_rag, memory_store, ollama_client, smart_router, sleep_inhibitor, smart_verify, compute_mesh, ventoy_sync, system_boost, tools, voice
from .catalog import GEMMA_CATALOG, is_gemma_model_name

APP_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = APP_ROOT / "frontend"
HW_PROFILE: dict[str, Any] = {}
STARTUP_SYNC: dict[str, Any] = {"completed": False, "keys_checked": 0, "keys_ok": 0, "apps_detected": 0}


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    global HW_PROFILE, STARTUP_SYNC
    db.init_db()
    await asyncio.to_thread(system_boost.recover_if_stale)
    from . import ollama_watchdog as _ow_boot
    _ow_boot.start_watchdog()

    # Run ALL hardware, app-discovery, and API key/token refreshes once at startup (parallel, capped at 8s)
    async def _safe(coro, fallback):
        try:
            return await asyncio.wait_for(coro, timeout=8.0)
        except Exception:
            return fallback

    hw_res, apps_res, keys_res = await asyncio.gather(
        _safe(asyncio.to_thread(hw_optimizer.detect_hardware), {}),
        _safe(asyncio.to_thread(integrations_apps.detect_all_apps, True), {}),
        _safe(asyncio.to_thread(integrations_gaming.startup_refresh_all_keys), {"checked": 0, "ok": 0}),
    )
    HW_PROFILE = hw_res or hw_optimizer.detect_hardware()
    STARTUP_SYNC = {
        "completed": True,
        "keys_checked": int((keys_res or {}).get("checked", 0)),
        "keys_ok": int((keys_res or {}).get("ok", 0)),
        "apps_detected": int((apps_res or {}).get("installed_curated_count", 0)),
    }
    try:
        compute_mesh.start_discovery_beacon(int(os.environ.get("GEMMA_PORT", "8420")))
    except Exception:
        pass
    yield
    try:
        compute_mesh.stop_discovery_beacon()
    except Exception:
        pass
    await asyncio.to_thread(system_boost.restore_boost)
    await asyncio.to_thread(db.optimize_db)
    from . import ollama_watchdog as _ow_stop
    await asyncio.to_thread(_ow_stop.stop_watchdog)
    await ollama_client.close_client()


_VERSION_FILE = Path(__file__).resolve().parents[1] / "VERSION"
APP_VERSION = _VERSION_FILE.read_text(encoding="utf-8").strip() if _VERSION_FILE.is_file() else "10.5.2"
app = FastAPI(title="Gemma Studio", version=APP_VERSION, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(GZipMiddleware, minimum_size=1024)

# ---- Gemma Studio v12.13.0 Zero-Trust Network, Anti-DNS-Rebinding & Anti-CSRF Middleware ----
import ipaddress as _zt_ipaddress
from urllib.parse import urlparse as _zt_urlparse
from starlette.middleware.base import BaseHTTPMiddleware as _ZTBaseMiddleware
from starlette.responses import JSONResponse as _ZTJSONResponse

_ZT_TAILSCALE_NET = _zt_ipaddress.ip_network("100.64.0.0/10")

def _zt_is_allowed_ip(raw_ip: str) -> bool:
    if not raw_ip:
        return True
    ip_str = raw_ip.strip().strip("[]").split("%")[0]
    if ip_str in ("localhost", "testclient"):
        return True
    try:
        addr = _zt_ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    if isinstance(addr, _zt_ipaddress.IPv6Address) and addr.ipv4_mapped:
        addr = addr.ipv4_mapped
    if addr.is_loopback or addr.is_private or addr.is_link_local:
        return True
    if isinstance(addr, _zt_ipaddress.IPv4Address) and addr in _ZT_TAILSCALE_NET:
        return True
    return False

def _zt_is_allowed_host(host_header: str) -> bool:
    if not host_header:
        return True
    h = host_header.strip().lower()
    if h.startswith("["):
        h = h.split("]", 1)[0].lstrip("[")
    else:
        h = h.split(":", 1)[0]
    if h in ("localhost", "127.0.0.1", "::1") or h.endswith(".local") or h.endswith(".ts.net") or h.endswith(".lan"):
        return True
    return _zt_is_allowed_ip(h)

class _GemmaZeroTrustSecurityMiddleware(_ZTBaseMiddleware):
    async def dispatch(self, request, call_next):
        client_ip = request.client.host if request.client else "127.0.0.1"
        if not _zt_is_allowed_ip(client_ip):
            return _ZTJSONResponse({"ok": False, "error": "Forbidden: public network access blocked by Zero-Trust policy"}, status_code=403)
        host_hdr = request.headers.get("host", "")
        if host_hdr and not _zt_is_allowed_host(host_hdr):
            return _ZTJSONResponse({"ok": False, "error": "Forbidden: untrusted Host header (DNS rebinding blocked)"}, status_code=403)
        origin = request.headers.get("origin", "")
        if origin and request.method.upper() in ("POST", "PUT", "DELETE", "PATCH"):
            try:
                parsed = _zt_urlparse(origin)
                ohost = (parsed.hostname or "").lower()
            except Exception:
                ohost = ""
            if not ohost or not _zt_is_allowed_host(ohost):
                return _ZTJSONResponse({"ok": False, "error": "Forbidden: cross-origin write blocked"}, status_code=403)
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Permissions-Policy", "geolocation=(), camera=(), microphone=(self)")
        return response

app.add_middleware(_GemmaZeroTrustSecurityMiddleware)
# ---- End Zero-Trust Security Middleware ----

# ---- Gemma Studio v12.14.0 100% Offline Air-Gap Privacy Shield ----
from backend import privacy_guard as _gemma_privacy_guard
_gemma_privacy_guard.init_privacy_guard(os.environ.get("GEMMA_STUDIO_DATA_DIR") or str(Path.home() / ".local/share/gemma-studio"))

@app.get("/api/privacy/offline")
async def api_get_privacy_offline():
    return _gemma_privacy_guard.get_privacy_status()

@app.post("/api/privacy/offline")
async def api_set_privacy_offline(payload: dict):
    enabled = bool(payload.get("enabled", True))
    return _gemma_privacy_guard.set_offline_mode(enabled)
# ---- End 100% Offline Air-Gap Privacy Shield ----




# ---- Request Schemas ----

class CreateConversationReq(BaseModel):
    model: str
    title: str = "New Chat"
    tag: str = "General"


class UpdateConversationReq(BaseModel):
    title: str | None = None
    model: str | None = None
    pinned: bool | None = None
    tag: str | None = None


class ModelSettingsReq(BaseModel):
    tools_enabled: bool = True
    web_access_enabled: bool = True
    google_suite_enabled: bool = True
    cad_tools_enabled: bool = True
    desktop_apps_enabled: bool = True
    enabled_tools: list[str] = Field(default_factory=lambda: list(tools.ALL_TOOL_IDS))
    thinking_mode: str = "auto"
    auto_optimize: bool = True
    num_thread: int | None = None
    num_ctx: int | None = None
    num_batch: int | None = None
    keep_alive: str = "-1"
    system_prompt: str = ""
    temperature: float | None = None
    top_p: float | None = None
    top_k: int | None = None
    repeat_penalty: float | None = None
    num_predict: int | None = None
    seed: int | None = None
    stream_enabled: bool = True
    agent_mode: str = "quick"
    compute_mode: str = "auto"


class CalibrateReq(BaseModel):
    model: str | None = None
    all_models: bool = False


class RecommendReq(BaseModel):
    prompt: str


class AdvisorKeyReq(BaseModel):
    api_key: str = ""


class PullModelReq(BaseModel):
    model: str


class CreateCustomModelReq(BaseModel):
    name: str
    from_model: str
    system_prompt: str = ""
    num_ctx: int | None = None
    num_thread: int | None = None
    temperature: float | None = None


class SaveCodeReq(BaseModel):
    filename: str
    code: str
    run_in_freecad: bool = False


class ChatStreamReq(BaseModel):
    conversation_id: str
    model: str
    content: str
    images: list[str] = Field(default_factory=list)
    thinking_override: str | None = None
    web_access_override: bool | None = None
    regenerate: bool = False
    agent_mode_override: str | None = None
    builder_submode: str | None = None
    auto_escalate_override: str | None = None


class StartCadJobReq(BaseModel):
    project_name: str
    brief: str
    model: str
    software: str = "freecad"
    max_iterations: int = 10


# ---- Health, Hardware Auto-Calibration & Models ----

@app.get("/api/health")
async def api_health() -> dict[str, Any]:
    global HW_PROFILE
    health, running, live_gpu, cpu_temp = await asyncio.gather(
        ollama_client.check_ollama_health(),
        ollama_client.list_running_models(),
        asyncio.to_thread(hw_optimizer._detect_gpu),
        asyncio.to_thread(hw_optimizer.read_cpu_temp_c),
    )
    hw = HW_PROFILE or hw_optimizer.detect_hardware()
    if live_gpu and hw.get("gpu") != live_gpu:
        hw = {**hw, "gpu": live_gpu}
        HW_PROFILE = hw
    return {
        **health,
        "running_models": running,
        "hardware": hw,
        "startup_sync": STARTUP_SYNC,
        "boost": system_boost.get_boost_status(),
        "cpu_temp_c": cpu_temp,
        "egpu_connected": bool(live_gpu.get("gpu_offload")),
    }




class BoostEngageReq(BaseModel):
    force: bool = False
    level: int | None = None


class BoostLevelReq(BaseModel):
    level: int = Field(ge=0, le=3)
    persist_default: bool = True


class BoostPrefsReq(BaseModel):
    default_level: int | None = None
    auto_boost_on_launch: bool | None = None




class ZramReq(BaseModel):
    enable: bool
    size_gb: int = Field(default=8, ge=2, le=16)


class TailscaleAccessReq(BaseModel):
    enable: bool


@app.get("/api/system/zram")
async def api_zram_status() -> dict[str, Any]:
    return await asyncio.to_thread(system_boost.get_zram_status)


@app.post("/api/system/zram")
async def api_zram_toggle(req: ZramReq) -> dict[str, Any]:
    return await asyncio.to_thread(system_boost.set_zram_safety_net, req.enable, req.size_gb)


@app.get("/api/system/tailscale")
async def api_tailscale_status() -> dict[str, Any]:
    return await asyncio.to_thread(system_boost.get_tailscale_access_status)


@app.post("/api/system/tailscale")
async def api_tailscale_toggle(req: TailscaleAccessReq) -> dict[str, Any]:
    return await asyncio.to_thread(system_boost.set_tailscale_remote_access, req.enable)


@app.get("/api/system/boost")
async def api_boost_status() -> dict[str, Any]:
    return system_boost.get_boost_status()


@app.post("/api/system/boost/level")
async def api_boost_set_level(req: BoostLevelReq) -> dict[str, Any]:
    return await asyncio.to_thread(system_boost.set_boost_level, req.level, persist_default=req.persist_default)


@app.post("/api/system/boost/engage")
async def api_boost_engage(req: BoostEngageReq = BoostEngageReq()) -> dict[str, Any]:
    return await asyncio.to_thread(system_boost.engage_boost, force=req.force, level=req.level)


@app.post("/api/system/boost/restore")
async def api_boost_restore() -> dict[str, Any]:
    return await asyncio.to_thread(system_boost.restore_boost)


@app.put("/api/system/boost/prefs")
async def api_boost_prefs(req: BoostPrefsReq) -> dict[str, Any]:
    updates = {k: v for k, v in req.model_dump().items() if v is not None}
    prefs = await asyncio.to_thread(system_boost.save_boost_prefs, updates)
    return {**system_boost.get_boost_status(), "prefs": prefs}



# ── Compute Mesh v8.2 (Offload Nodes + Big Brain llama.cpp RPC Pool) ────────
class MeshConfigReq(BaseModel):
    mode: str | None = None
    pinned_node_id: str | None = None
    max_temp_c: int | None = None
    min_battery_pct: int | None = None
    pool_model_path: str | None = None
    regenerate_token: bool | None = None


class MeshAddNodeReq(BaseModel):
    name: str
    host: str
    port: int = 8790
    link_type: str = "LAN"


class MeshToggleNodeReq(BaseModel):
    enabled: bool = True


class MeshPoolStartReq(BaseModel):
    model_path: str | None = None


@app.get("/api/mesh/status")
async def api_mesh_status(force: bool = False) -> dict[str, Any]:
    return await compute_mesh.scan_nodes(force=force)


@app.post("/api/mesh/scan")
async def api_mesh_scan() -> dict[str, Any]:
    return await compute_mesh.scan_nodes(force=True)


@app.post("/api/mesh/test-host")
async def api_mesh_test_host(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    host = str((payload or {}).get("host") or "").strip()
    port_raw = (payload or {}).get("port")
    port = int(port_raw) if str(port_raw or "").isdigit() else None
    return await compute_mesh.test_host_connection(host, port)



@app.get("/api/mesh/firewall-status")
async def api_mesh_firewall_status() -> dict[str, Any]:
    """Check whether the host OS firewall is blocking LAN pairing ports (8420/tcp, 8421/tcp, 48420/udp)."""
    from . import firewall_setup as _fw
    return await asyncio.to_thread(_fw.get_firewall_status)


@app.post("/api/mesh/open-firewall")
async def api_mesh_open_firewall(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    """Automatically open LAN pairing ports on the host OS firewall (pkexec on desktop, sudo -S in Game Mode)."""
    from . import firewall_setup as _fw
    pw = (payload or {}).get("password")
    sudo_pw = str(pw) if isinstance(pw, str) and pw else None
    return await asyncio.to_thread(_fw.ensure_firewall_open, allow_gui_prompt=True, sudo_password=sudo_pw)


@app.post("/api/mesh/pair-peer")
async def api_mesh_pair_peer(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    host = str((payload or {}).get("host") or "").strip()
    name = str((payload or {}).get("name") or "").strip()
    if not host:
        return {"ok": False, "error": "Enter a peer IP or Tailscale hostname."}
    return await compute_mesh.pair_with_peer(raw_host=host, custom_name=name)


@app.post("/api/mesh/pair-handshake")
async def api_mesh_pair_handshake(request: Request, payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    """Receive and confirm a reciprocal 2-way pair handshake from another Gemma Studio device."""
    data = payload or {}
    peer_host = str(data.get("host") or "").strip()
    if (not peer_host or peer_host.startswith("127.")) and request.client and request.client.host:
        peer_host = request.client.host
    peer_name = str(data.get("name") or peer_host).strip()
    peer_port = int(data.get("port") or 8420)
    link_type = str(data.get("link_type") or "LAN").strip()
    try:
        return compute_mesh.accept_pair_handshake(peer_name, peer_host, peer_port, link_type)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.put("/api/mesh/config")
async def api_mesh_config(req: MeshConfigReq) -> dict[str, Any]:
    cfg = compute_mesh.update_mesh_config(req.model_dump(exclude_none=True))
    return {"ok": True, "config": cfg}


@app.post("/api/mesh/nodes")
async def api_mesh_add_node(req: MeshAddNodeReq) -> dict[str, Any]:
    res = await compute_mesh.pair_with_peer(req.name, req.host, req.port, req.link_type)
    if not res.get("ok"):
        return res
    return res


@app.put("/api/mesh/nodes/{node_id:path}/toggle")
async def api_mesh_toggle_node(node_id: str, req: MeshToggleNodeReq) -> dict[str, Any]:
    cfg = compute_mesh.set_node_enabled(node_id, req.enabled)
    return {"ok": True, "config": cfg}


class MeshNodeModeReq(BaseModel):
    mode: str = "offload"


@app.post("/api/mesh/nodes/{node_id:path}/mode")
async def api_mesh_node_mode(node_id: str, req: MeshNodeModeReq) -> dict[str, Any]:
    return await compute_mesh.remote_set_node_mode(node_id, req.mode)


@app.delete("/api/mesh/nodes/{node_id:path}")
async def api_mesh_delete_node(node_id: str) -> dict[str, Any]:
    cfg = compute_mesh.remove_saved_node(node_id)
    return {"ok": True, "config": cfg}


@app.post("/api/mesh/pool/start")
async def api_mesh_pool_start(req: MeshPoolStartReq) -> dict[str, Any]:
    return compute_mesh.start_rpc_pool(req.model_path)


@app.post("/api/mesh/pool/stop")
async def api_mesh_pool_stop() -> dict[str, Any]:
    return compute_mesh.stop_rpc_pool()




class MeshPushModelReq(BaseModel):
    local_path: str


class BenchImportReq(BaseModel):
    report_path: str
    model: str = ""


@app.post("/api/mesh/nodes/{node_id:path}/benchmark")
async def api_mesh_benchmark_node(node_id: str) -> dict[str, Any]:
    return await compute_mesh.benchmark_node(node_id)


@app.post("/api/mesh/nodes/{node_id:path}/push-model")
async def api_mesh_push_model(node_id: str, req: MeshPushModelReq) -> dict[str, Any]:
    return await compute_mesh.push_model_to_node(node_id, req.local_path)


def _scan_bench_reports() -> list[dict[str, Any]]:
    """Locate Gemma Bench v4.1 Markdown/HTML reports on mounted Ventoy USBs or ~/Bench_Reports."""
    roots: list[Path] = [Path.home() / "Bench_Reports"]
    user = os.environ.get("USER") or ""
    for base in (Path("/run/media") / user, Path("/media") / user, Path("/media"), Path("/mnt")):
        if base.exists() and base.is_dir():
            try:
                for child in base.iterdir():
                    br = child / "Bench_Reports"
                    if br.exists() and br.is_dir():
                        roots.append(br)
            except Exception:
                continue
    found: list[dict[str, Any]] = []
    seen: set[str] = set()
    for r in roots:
        if not r.exists():
            continue
        for fp in sorted(r.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True):
            rp = str(fp.resolve())
            if rp in seen:
                continue
            seen.add(rp)
            st = fp.stat()
            found.append({
                "name": fp.name,
                "path": rp,
                "source": r.parent.name if r.parent != Path.home() else "Home",
                "size_kb": round(st.st_size / 1024, 1),
                "mtime": int(st.st_mtime),
            })
    return found[:30]


@app.get("/api/bench/reports")
async def api_bench_list_reports() -> dict[str, Any]:
    return {"ok": True, "reports": _scan_bench_reports()}


@app.post("/api/bench/import")
async def api_bench_import_report(req: BenchImportReq) -> dict[str, Any]:
    rp = Path(req.report_path or "").expanduser()
    if not rp.exists() or not rp.is_file():
        raise HTTPException(status_code=404, detail="Bench report file not found")
    raw = rp.read_text(encoding="utf-8", errors="replace")[:48000]
    title = f"Bench Import: {rp.stem}"[:56]
    conv = db.create_conversation(title=title, model=req.model or "gemma3:4b", tag="Bench Diagnostics")
    prompt = (
        f"Imported Gemma Bench v4.1 diagnostic report (`{rp.name}`). "
        f"Review the hardware telemetry, SMART/disk health, thermals, and error logs below, "
        f"then highlight the top issues and recommended repair steps:\n\n{raw}"
    )
    db.add_message(conv["id"], "user", prompt, model=req.model or "gemma3:4b")
    return {"ok": True, "conversation_id": conv["id"], "title": title, "chars": len(raw)}



class VentoySyncReq(BaseModel):
    ventoy_root: str = ""
    theme: str = "obsidian"
    theme_tokens: dict[str, str] = Field(default_factory=dict)
    shop_memory: list[str] = Field(default_factory=list)
    preferred_bench_model: str = ""


class VentoyPushModelReq(BaseModel):
    ventoy_root: str = ""
    model_path: str


class BenchDiffReq(BaseModel):
    before_path: str
    after_path: str
    model: str = ""
    create_chat: bool = True


class BenchCustomerSummaryReq(BaseModel):
    report_path: str
    shop_name: str = "Gemma Suite Diagnostics"
    model: str = ""
    create_chat: bool = False


@app.get("/api/ventoy/status")
async def api_ventoy_status(ventoy_root: str = "") -> dict[str, Any]:
    drives = await asyncio.to_thread(ventoy_sync.detect_ventoy_drives, ventoy_root)
    return {"ok": True, "drives": drives, "detected": len(drives) > 0}


@app.post("/api/ventoy/sync")
async def api_ventoy_sync(req: VentoySyncReq) -> dict[str, Any]:
    root = req.ventoy_root
    if not root:
        drives = await asyncio.to_thread(ventoy_sync.detect_ventoy_drives, "")
        if not drives:
            return {"ok": False, "error": "No Ventoy USB drive detected. Plug in your Ventoy stick or pass ventoy_root."}
        root = drives[0]["root"]
    mcfg = compute_mesh.get_mesh_config()
    mesh_token = str(mcfg.get("token") or "")
    return await asyncio.to_thread(
        ventoy_sync.sync_to_ventoy,
        root,
        req.theme,
        req.theme_tokens,
        req.shop_memory,
        req.preferred_bench_model,
        mesh_token,
    )


@app.post("/api/ventoy/push-model")
async def api_ventoy_push_model(req: VentoyPushModelReq) -> dict[str, Any]:
    root = req.ventoy_root
    if not root:
        drives = await asyncio.to_thread(ventoy_sync.detect_ventoy_drives, "")
        if not drives:
            return {"ok": False, "error": "No Ventoy USB drive detected."}
        root = drives[0]["root"]
    return await asyncio.to_thread(ventoy_sync.push_model_to_ventoy, root, req.model_path)


@app.get("/api/bench/reports/structured")
async def api_bench_structured_reports(ventoy_root: str = "") -> dict[str, Any]:
    reports = await asyncio.to_thread(ventoy_sync.list_structured_bench_reports, ventoy_root)
    return {"ok": True, "reports": reports}


@app.post("/api/bench/diff")
async def api_bench_diff(req: BenchDiffReq) -> dict[str, Any]:
    try:
        diff = await asyncio.to_thread(ventoy_sync.diff_bench_reports, req.before_path, req.after_path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    if req.create_chat:
        title = f"Bench Diff: {diff.get('hostname') or 'Target PC'}"[:56]
        conv = db.create_conversation(title=title, model=req.model or "gemma3:4b", tag="Bench Diagnostics")
        db.add_message(conv["id"], "user", f"Compare these two Gemma Bench v4 runs:\n\n{diff['markdown']}", model=req.model or "gemma3:4b")
        diff["conversation_id"] = conv["id"]
        diff["title"] = title
    return diff


@app.post("/api/bench/customer-summary")
async def api_bench_customer_summary(req: BenchCustomerSummaryReq) -> dict[str, Any]:
    try:
        res = await asyncio.to_thread(ventoy_sync.build_customer_health_summary, req.report_path, req.shop_name)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    if req.create_chat:
        title = f"Customer Summary: {res.get('hostname') or 'PC'}"[:56]
        conv = db.create_conversation(title=title, model=req.model or "gemma3:4b", tag="Bench Diagnostics")
        db.add_message(conv["id"], "assistant", res["summary_markdown"], model=req.model or "gemma3:4b")
        res["conversation_id"] = conv["id"]
    return res


@app.get("/api/mesh/nodes/{node_id:path}/bench-live")
async def api_mesh_bench_live(node_id: str) -> dict[str, Any]:
    return await asyncio.to_thread(compute_mesh.fetch_bench_live, node_id)


@app.get("/api/mesh/export-kit")
async def api_mesh_export_kit() -> Response:
    data = compute_mesh.build_pairing_kit_zip()
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="gemma-node-pair-kit.zip"'},
    )

@app.post("/api/hardware/calibrate")
async def api_hardware_calibrate(req: CalibrateReq) -> dict[str, Any]:
    """Re-scan live hardware and instantly calibrate parameters for the active model (or all installed models)."""
    global HW_PROFILE
    HW_PROFILE = await asyncio.to_thread(hw_optimizer.detect_hardware)

    targets: list[str] = []
    if req.all_models:
        try:
            targets = [m["name"] for m in await ollama_client.list_gemma_models()]
        except Exception:
            targets = [req.model] if req.model else []
    elif req.model:
        targets = [req.model]

    calibrated: list[dict[str, Any]] = []
    active_settings: dict[str, Any] | None = None
    active_preset: dict[str, Any] | None = None

    for mname in targets:
        try:
            caps = await ollama_client.inspect_model(mname)
        except Exception:
            caps = {}
        cur = db.get_model_settings(mname, tools.ALL_TOOL_IDS)
        rx = hw_optimizer.prescribe_model_options(mname, caps, HW_PROFILE, compute_mode=cur.get("compute_mode", "auto"))
        opts = rx["options"]
        saved = db.save_model_settings(
            mname,
            tools_enabled=cur["tools_enabled"],
            web_access_enabled=cur["web_access_enabled"],
            google_suite_enabled=cur["google_suite_enabled"],
            cad_tools_enabled=cur["cad_tools_enabled"],
            desktop_apps_enabled=cur.get("desktop_apps_enabled", True),
            enabled_tools=cur["enabled_tools"],
            thinking_mode=cur["thinking_mode"],
            auto_optimize=True,
            num_thread=opts["num_thread"],
            num_ctx=opts["num_ctx"],
            num_batch=opts["num_batch"],
            keep_alive=str(rx["keep_alive"]),
            system_prompt=cur["system_prompt"],
            temperature=opts["temperature"],
            top_p=opts["top_p"],
            top_k=opts["top_k"],
            repeat_penalty=opts["repeat_penalty"],
            num_predict=opts["num_predict"],
            seed=None,
            stream_enabled=cur.get("stream_enabled", True),
            agent_mode=cur.get("agent_mode", "quick"),
            compute_mode=cur.get("compute_mode", "auto"),
        )
        calibrated.append({"model": mname, "summary": rx["summary"]})
        if mname == req.model or active_settings is None:
            active_settings = saved
            active_preset = rx

    return {
        "hardware": HW_PROFILE,
        "startup_sync": STARTUP_SYNC,
        "calibrated": calibrated,
        "settings": active_settings,
        "hardware_preset": active_preset,
    }


@app.get("/api/advisor/status")
async def api_advisor_status() -> dict[str, Any]:
    return {
        "has_gemini_key": bool(advisor.get_gemini_key()),
        "gemini_model": advisor.DEFAULT_GEMINI_ROUTER_MODEL,
    }


@app.post("/api/advisor/key")
async def api_advisor_key(req: AdvisorKeyReq) -> dict[str, Any]:
    has_key = advisor.save_gemini_key(req.api_key)
    return {"has_gemini_key": has_key, "gemini_model": advisor.DEFAULT_GEMINI_ROUTER_MODEL}


@app.post("/api/models/recommend")
async def api_recommend_model(req: RecommendReq) -> dict[str, Any]:
    prompt = req.prompt.strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="Tell me what you want to do first.")
    hw = HW_PROFILE or hw_optimizer.detect_hardware()
    try:
        installed = await ollama_client.list_gemma_models()
    except Exception:
        installed = []
    caps_by_model: dict[str, dict[str, Any]] = {}
    if installed:
        results = await asyncio.gather(
            *(ollama_client.inspect_model(m["name"]) for m in installed),
            return_exceptions=True,
        )
        for m, res in zip(installed, results):
            if isinstance(res, dict):
                caps_by_model[m["name"]] = res
    return await advisor.recommend_model(prompt, installed, caps_by_model, hw)


@app.get("/api/models")
async def api_models() -> dict[str, Any]:
    try:
        installed = await ollama_client.list_gemma_models()
    except Exception:
        installed = []
    return {
        "models": installed,
        "cloud_models": gemini_cloud.CLOUD_GEMINI_MODELS,
        "has_gemini_key": bool(advisor.get_gemini_key()),
    }


@app.get("/api/models/catalog")
async def api_catalog() -> dict[str, Any]:
    installed_names: set[str] = set()
    try:
        installed = await ollama_client.list_gemma_models()
        installed_names = {m["name"] for m in installed}
    except Exception:
        pass
    items = [
        {**entry, "installed": entry["tag"] in installed_names or f"{entry['tag']}:latest" in installed_names}
        for entry in GEMMA_CATALOG
    ]
    return {"catalog": items}


@app.get("/api/models/{model_name:path}/capabilities")
async def api_model_capabilities(model_name: str, refresh: bool = Query(default=False)) -> dict[str, Any]:
    settings = db.get_model_settings(model_name, tools.ALL_TOOL_IDS)
    if gemini_cloud.is_cloud_gemini(model_name):
        caps = gemini_cloud.get_cloud_capabilities(model_name)
        cloud_rx = {
            "options": {"num_thread": 0, "num_ctx": 1048576, "num_batch": 0, "temperature": 0.7, "top_p": 0.95, "top_k": 64, "repeat_penalty": 1.0, "num_predict": -1},
            "keep_alive": "-1",
            "compute_label": "Google Cloud API",
            "summary": "Cloud Gemini · 1M context · Zero local RAM/CPU usage",
        }
        return {"capabilities": caps, "settings": settings, "hardware_preset": cloud_rx}
    try:
        caps = await ollama_client.inspect_model(model_name, force_refresh=refresh)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Could not inspect {model_name}: {exc}") from exc
    hw_rx = hw_optimizer.prescribe_model_options(model_name, caps, HW_PROFILE, compute_mode=settings.get("compute_mode", "auto"))
    return {"capabilities": caps, "settings": settings, "hardware_preset": hw_rx}


@app.put("/api/models/{model_name:path}/settings")
async def api_save_model_settings(model_name: str, req: ModelSettingsReq) -> dict[str, Any]:
    valid_tools = [t for t in req.enabled_tools if t in tools.TOOL_MAP]
    saved = db.save_model_settings(
        model_name,
        tools_enabled=req.tools_enabled,
        web_access_enabled=req.web_access_enabled,
        google_suite_enabled=req.google_suite_enabled,
        cad_tools_enabled=req.cad_tools_enabled,
        desktop_apps_enabled=req.desktop_apps_enabled,
        enabled_tools=valid_tools,
        thinking_mode=req.thinking_mode,
        auto_optimize=req.auto_optimize,
        num_thread=req.num_thread,
        num_ctx=req.num_ctx,
        num_batch=req.num_batch,
        keep_alive=req.keep_alive,
        system_prompt=req.system_prompt,
        temperature=req.temperature,
        top_p=req.top_p,
        top_k=req.top_k,
        repeat_penalty=req.repeat_penalty,
        num_predict=req.num_predict,
        seed=req.seed,
        stream_enabled=req.stream_enabled,
        agent_mode=req.agent_mode,
        compute_mode=req.compute_mode,
    )
    return {"settings": saved}


@app.post("/api/models/{model_name:path}/unload")
async def api_unload_model(model_name: str) -> dict[str, Any]:
    try:
        await ollama_client.unload_model(model_name)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"unloaded": model_name}


@app.delete("/api/models/{model_name:path}")
async def api_delete_model(model_name: str) -> dict[str, Any]:
    try:
        await ollama_client.delete_model(model_name)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"deleted": model_name}


@app.post("/api/models/pull")
async def api_pull_model(req: PullModelReq) -> StreamingResponse:
    tag = req.model.strip()
    if not tag or not is_gemma_model_name(tag):
        raise HTTPException(status_code=400, detail="Gemma Studio only installs official Gemma family models.")

    async def event_stream() -> AsyncIterator[str]:
        sleep_inhibitor.acquire()
        try:
            async for chunk in ollama_client.stream_pull_model(tag):
                yield f"data: {json.dumps(chunk)}\n\n"
            yield f"data: {json.dumps({'status': 'done', 'done': True})}\n\n"
        except Exception as exc:
            yield f"data: {json.dumps({'error': str(exc)})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@app.post("/api/models/create")
async def api_create_custom_model(req: CreateCustomModelReq) -> dict[str, Any]:
    clean_name = re.sub(r"[^a-zA-Z0-9_.:-]+", "-", req.name.strip()).strip("-")
    if not clean_name:
        raise HTTPException(status_code=400, detail="Custom model name is required.")
    if not is_gemma_model_name(req.from_model):
        raise HTTPException(status_code=400, detail="Base model must be a Gemma model.")
    params: dict[str, Any] = {}
    if req.num_ctx:
        params["num_ctx"] = int(req.num_ctx)
    if req.num_thread:
        params["num_thread"] = int(req.num_thread)
    if req.temperature is not None:
        params["temperature"] = float(req.temperature)
    try:
        res = await ollama_client.create_custom_model(
            name=clean_name, from_model=req.from_model, system=req.system_prompt, parameters=params
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Could not create {clean_name}: {exc}") from exc
    return {"created": clean_name, "result": res}


@app.post("/api/workspace/save-code")
async def api_save_code(req: SaveCodeReq) -> dict[str, Any]:
    safe_name = re.sub(r"[^a-zA-Z0-9_.-]+", "_", req.filename.strip()) or "gemma_snippet.py"
    out_dir = Path.home() / "Workspace" / "Gemma_Snippets"
    out_dir.mkdir(parents=True, exist_ok=True)
    fpath = out_dir / safe_name
    fpath.write_text(req.code, encoding="utf-8")
    result: dict[str, Any] = {"saved_path": str(fpath)}
    if req.run_in_freecad:
        cad_res = await integrations_cad.execute_cad_tool(
            "cad_freecad_script", {"project_name": fpath.stem, "script": req.code}
        )
        result["freecad_output"] = cad_res
    return result


@app.get("/api/backup/export")
async def api_backup_export() -> JSONResponse:
    data = db.export_backup()
    return JSONResponse(
        content=data,
        headers={"Content-Disposition": 'attachment; filename="gemma-studio-backup.json"'},
    )


@app.post("/api/backup/sync-workspace")
async def api_backup_sync_workspace() -> dict[str, Any]:
    data = db.export_backup()
    out_dir = Path.home() / "Workspace" / "Gemma_Studio_Backups"
    out_dir.mkdir(parents=True, exist_ok=True)
    fpath = out_dir / "gemma-studio-backup.json"
    fpath.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return {"saved_path": str(fpath), "conversations": len(data["conversations"])}


@app.post("/api/backup/import")
async def api_backup_import(file: UploadFile = File(...)) -> dict[str, Any]:
    raw = await file.read()
    try:
        parsed = json.loads(raw.decode("utf-8"))
        counts = db.import_backup(parsed)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid backup file: {exc}") from exc
    return {"restored": counts}


# ---- Integrations: Google Workspace & Local 3D CAD Lab ----

class LaunchAppReq(BaseModel):
    app: str
    target: str = ""


class AppOverrideReq(BaseModel):
    app_id: str
    custom_path: str


class AppInstallReq(BaseModel):
    app_id: str


@app.get("/api/integrations/status")
async def api_integrations_status(refresh: bool = Query(default=False)) -> dict[str, Any]:
    google_st, cad_st, desk_st = await asyncio.gather(
        asyncio.to_thread(integrations_google.get_google_status),
        asyncio.to_thread(integrations_cad.detect_cad_apps),
        asyncio.to_thread(integrations_apps.detect_all_apps, refresh),
    )
    return {"google": google_st, "cad": cad_st, "desktop": desk_st}


@app.post("/api/integrations/apps/launch")
async def api_launch_desktop_app(req: LaunchAppReq) -> dict[str, Any]:
    msg = await asyncio.to_thread(integrations_apps.launch_app_by_name, req.app, req.target)
    return {"message": msg}


@app.post("/api/integrations/apps/override")
async def api_set_app_override(req: AppOverrideReq) -> dict[str, Any]:
    try:
        res = await asyncio.to_thread(integrations_apps.set_app_override, req.app_id, req.custom_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return res


@app.delete("/api/integrations/apps/override/{app_id}")
async def api_clear_app_override(app_id: str) -> dict[str, Any]:
    return await asyncio.to_thread(integrations_apps.clear_app_override, app_id)


@app.post("/api/integrations/apps/install")
async def api_install_desktop_app(req: AppInstallReq) -> dict[str, Any]:
    try:
        return await asyncio.to_thread(integrations_apps.install_curated_app, req.app_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


class PromptDetectReq(BaseModel):
    prompt: str = ""


class NotificationPushReq(BaseModel):
    title: str = "Notice"
    message: str = ""
    level: str = "info"
    category: str = "system"


@app.post("/api/integrations/apps/detect-for-prompt")
async def api_detect_tools_for_prompt(req: PromptDetectReq) -> dict[str, Any]:
    suggestions = await asyncio.to_thread(integrations_apps.detect_missing_tools_for_prompt, req.prompt)
    return {"ok": True, "suggestions": suggestions}


@app.get("/api/jobs")
async def api_list_jobs() -> dict[str, Any]:
    return job_manager.get_snapshot()


@app.get("/api/jobs/{job_id}")
async def api_get_job(job_id: str) -> dict[str, Any]:
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return {"ok": True, "job": job}


@app.post("/api/jobs/notifications/read")
async def api_mark_notifications_read() -> dict[str, Any]:
    return job_manager.mark_all_read()


@app.post("/api/jobs/notifications/clear")
async def api_clear_notifications() -> dict[str, Any]:
    return job_manager.clear_notifications(clear_finished_jobs=True)


@app.post("/api/jobs/notifications/push")
async def api_push_notification(req: NotificationPushReq) -> dict[str, Any]:
    entry = job_manager.add_notification(req.title, req.message, req.level, req.category)
    return {"ok": True, "notification": entry}


# ---- Gaming Accounts & Custom API Vault ----

class GamingServiceReq(BaseModel):
    provider_id: str
    api_key: str = ""
    secondary: str = ""


class CustomApiReq(BaseModel):
    name: str
    base_url: str
    api_key: str = ""
    auth_type: str = "bearer"
    header_name: str = "X-API-Key"
    key_url: str = ""


@app.get("/api/gaming/status")
async def api_gaming_status() -> dict[str, Any]:
    return await asyncio.to_thread(integrations_gaming.get_gaming_status)


@app.post("/api/gaming/services")
async def api_save_gaming_service(req: GamingServiceReq) -> dict[str, Any]:
    try:
        return await asyncio.to_thread(
            integrations_gaming.save_gaming_service,
            req.provider_id,
            req.api_key,
            req.secondary,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/gaming/services/{provider_id}")
async def api_remove_gaming_service(provider_id: str) -> dict[str, Any]:
    return await asyncio.to_thread(integrations_gaming.remove_gaming_service, provider_id)


@app.post("/api/gaming/custom-apis")
async def api_save_custom_api(req: CustomApiReq) -> dict[str, Any]:
    try:
        return await asyncio.to_thread(
            integrations_gaming.save_custom_api,
            req.name,
            req.base_url,
            req.api_key,
            req.auth_type,
            req.header_name,
            req.key_url,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/gaming/custom-apis/{api_id}")
async def api_remove_custom_api(api_id: str) -> dict[str, Any]:
    return await asyncio.to_thread(integrations_gaming.remove_custom_api, api_id)


# ---- Unified Saved API Key Vault (View / Copy / Auto-Refresh) ----

@app.get("/api/keys/vault")
async def api_list_saved_keys() -> dict[str, Any]:
    return {"keys": await asyncio.to_thread(integrations_gaming.list_saved_keys)}


@app.get("/api/keys/vault/{source}/{key_id}/reveal")
async def api_reveal_saved_key(source: str, key_id: str) -> dict[str, Any]:
    try:
        key = await asyncio.to_thread(integrations_gaming.reveal_saved_key, source, key_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"key": key}


@app.post("/api/keys/vault/{source}/{key_id}/refresh")
async def api_refresh_saved_key(source: str, key_id: str) -> dict[str, Any]:
    try:
        return await asyncio.to_thread(integrations_gaming.refresh_or_verify_key, source, key_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

# ---- Shared Theme Preferences (synced with Installer & Updater GUI) ----

class ThemePrefReq(BaseModel):
    theme: str
    mode: str = "auto"
    mode_pref: str | None = None


@app.get("/api/prefs/theme")
async def api_get_theme_prefs() -> dict[str, str]:
    import gemma_studio_theme
    return gemma_studio_theme.load_theme_prefs(force_os_detect=True)


@app.post("/api/prefs/theme")
async def api_save_theme_prefs(req: ThemePrefReq) -> dict[str, str]:
    import gemma_studio_theme
    return gemma_studio_theme.save_theme_prefs(req.theme, req.mode, req.mode_pref)



@app.post("/api/integrations/google/credentials")
async def api_upload_google_creds(file: UploadFile = File(...)) -> dict[str, Any]:
    raw = await file.read()
    try:
        st = await asyncio.to_thread(integrations_google.save_credentials_json, raw)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"google": st}


@app.post("/api/integrations/google/connect")
async def api_connect_google() -> dict[str, Any]:
    try:
        st = await asyncio.to_thread(integrations_google.start_oauth_flow)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"google": st}


@app.post("/api/integrations/google/disconnect")
async def api_disconnect_google() -> dict[str, Any]:
    st = await asyncio.to_thread(integrations_google.disconnect_google)
    return {"google": st}


@app.get("/api/cad/jobs")
async def api_list_cad_jobs() -> dict[str, Any]:
    return {"jobs": integrations_cad.list_design_jobs()}


@app.post("/api/cad/jobs")
async def api_start_cad_job(req: StartCadJobReq) -> dict[str, Any]:
    if not req.brief.strip():
        raise HTTPException(status_code=400, detail="Design brief is required.")
    job = integrations_cad.start_design_job(
        project_name=req.project_name,
        brief=req.brief,
        model=req.model,
        software=req.software,
        max_iterations=req.max_iterations,
    )
    return {"job": job}


@app.post("/api/cad/jobs/{job_id}/stop")
async def api_stop_cad_job(job_id: str) -> dict[str, Any]:
    job = integrations_cad.stop_design_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Design job not found")
    return {"job": job}




# ---- Gemini Link Vault (Import, Sync & Continue Gemini Chats) ----

class GeminiImportUrlReq(BaseModel):
    url: str
    title: str = ""


class GeminiImportTextReq(BaseModel):
    title: str = ""
    content: str


class GeminiImportDocReq(BaseModel):
    doc_id: str
    title: str = ""


class GeminiToChatReq(BaseModel):
    model: str


@app.get("/api/gemini-link")
async def api_list_gemini_links(q: str = Query(default=""), sync: bool = Query(default=False)) -> dict[str, Any]:
    sync_info = await asyncio.to_thread(integrations_gemini.sync_gemini_inbox) if sync else None
    items = db.list_gemini_imports(search=q)
    return {
        "items": [
            {
                "id": it["id"],
                "title": it["title"],
                "source_type": it["source_type"],
                "source_ref": it["source_ref"],
                "preview": " ".join((it.get("content") or "").split())[:180],
                "chars": len(it.get("content") or ""),
                "created_at": it["created_at"],
            }
            for it in items
        ],
        "inbox_dir": str(integrations_gemini.GEMINI_INBOX_DIR),
        "google_connected": integrations_google.TOKEN_PATH.exists(),
        "sync_info": sync_info,
    }


@app.post("/api/gemini-link/import-url")
async def api_gemini_import_url(req: GeminiImportUrlReq) -> dict[str, Any]:
    try:
        item = await integrations_gemini.import_from_share_url(req.url, req.title)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"item": item}


@app.post("/api/gemini-link/import-text")
async def api_gemini_import_text(req: GeminiImportTextReq) -> dict[str, Any]:
    try:
        item = integrations_gemini.import_from_text(req.title, req.content)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"item": item}


@app.post("/api/gemini-link/import-file")
async def api_gemini_import_file(file: UploadFile = File(...)) -> dict[str, Any]:
    raw = await file.read()
    try:
        item = await asyncio.to_thread(integrations_gemini.import_from_file_bytes, file.filename or "gemini_chat.txt", raw)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"item": item}


@app.post("/api/gemini-link/sync-inbox")
async def api_gemini_sync_inbox() -> dict[str, Any]:
    return await asyncio.to_thread(integrations_gemini.sync_gemini_inbox)


@app.get("/api/gemini-link/drive-docs")
async def api_gemini_drive_docs(q: str = Query(default="")) -> dict[str, Any]:
    try:
        docs = await asyncio.to_thread(integrations_gemini.list_gemini_drive_docs, q)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"docs": docs}


@app.post("/api/gemini-link/import-doc")
async def api_gemini_import_doc(req: GeminiImportDocReq) -> dict[str, Any]:
    try:
        item = await asyncio.to_thread(integrations_gemini.import_google_doc, req.doc_id, req.title)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"item": item}


@app.post("/api/gemini-link/{item_id}/to-chat")
async def api_gemini_to_chat(item_id: str, req: GeminiToChatReq) -> dict[str, Any]:
    item = db.get_gemini_import(item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Imported Gemini chat not found")
    conv = db.create_conversation(model=req.model, title=f"Gemini: {item['title'][:42]}", tag="Gemini")
    context_body = (
        f"[Imported from Gemini Link — {item['title']} ({item['source_type']})]\n\n"
        f"{item['content'][:16000]}"
    )
    db.add_message(conv["id"], "user", context_body, model=req.model)
    db.add_message(
        conv["id"],
        "assistant",
        f"I've loaded your Gemini conversation **{item['title']}** into this chat. What would you like to build, refine, or continue from here?",
        model=req.model,
    )
    return {"conversation": db.get_conversation(conv["id"])}


@app.delete("/api/gemini-link/{item_id}")
async def api_delete_gemini_link(item_id: str) -> dict[str, Any]:
    if not db.delete_gemini_import(item_id):
        raise HTTPException(status_code=404, detail="Imported Gemini chat not found")
    return {"deleted": item_id}


# ---- Tools Registry ----

@app.get("/api/tools")
async def api_tools() -> dict[str, Any]:
    return {
        "tools": [
            {"id": t["id"], "label": t["label"], "category": t.get("category", "local"), "description": t["description"]}
            for t in tools.TOOL_DEFINITIONS
        ]
    }


# ---- Conversations & History ----

@app.get("/api/conversations")
async def api_list_conversations(q: str = Query(default=""), tag: str = Query(default="")) -> dict[str, Any]:
    return {"conversations": db.list_conversations(search=q, tag=tag)}


@app.post("/api/conversations")
async def api_create_conversation(req: CreateConversationReq) -> dict[str, Any]:
    return {"conversation": db.create_conversation(model=req.model, title=req.title, tag=req.tag)}


@app.get("/api/conversations/{cid}")
async def api_get_conversation(cid: str) -> dict[str, Any]:
    conv = db.get_conversation(cid)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"conversation": conv}


@app.patch("/api/conversations/{cid}")
async def api_update_conversation(cid: str, req: UpdateConversationReq) -> dict[str, Any]:
    conv = db.update_conversation(cid, title=req.title, model=req.model, pinned=req.pinned, tag=req.tag)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"conversation": conv}


@app.post("/api/conversations/{cid}/fork")
async def api_fork_conversation(cid: str, up_to: str | None = Query(default=None)) -> dict[str, Any]:
    forked = db.fork_conversation(cid, up_to_message_id=up_to)
    if not forked:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"conversation": forked}


@app.post("/api/conversations/{cid}/truncate/{mid}")
async def api_truncate_conversation(cid: str, mid: str) -> dict[str, Any]:
    if not db.truncate_from_message(cid, mid):
        raise HTTPException(status_code=404, detail="Message not found")
    return {"truncated": mid}


@app.delete("/api/conversations/{cid}")
async def api_delete_conversation(cid: str) -> dict[str, Any]:
    if not db.delete_conversation(cid):
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"deleted": cid}


# ---- Google Voice Recognition ----

@app.post("/api/voice/transcribe")
async def api_voice_transcribe(audio: UploadFile = File(...), lang: str = Query(default="en-US")) -> dict[str, str]:
    wav_bytes = await audio.read()
    return await asyncio.to_thread(voice.transcribe_wav_google, wav_bytes, lang)


# ---- Streaming Chat + Live Parameters + Multi-Integration Tool Loop ----

def _resolve_think_param(caps: dict[str, Any], mode: str) -> Any:
    if not caps.get("thinking"):
        return None
    m = (mode or "auto").strip().lower()
    if m == "auto":
        return None
    if m == "off":
        return False
    if m == "on":
        return True
    for val in caps.get("thinking_values") or []:
        if isinstance(val, str) and val.lower() == m:
            return val
    return True


def _build_ollama_history(messages: list[dict[str, Any]], system_prompt: str, allow_vision: bool) -> list[dict[str, Any]]:
    history: list[dict[str, Any]] = []
    if system_prompt.strip():
        history.append({"role": "system", "content": system_prompt.strip()})
    for m in messages:
        if m["role"] not in ("user", "assistant"):
            continue
        entry: dict[str, Any] = {"role": m["role"], "content": m.get("content", "")}
        if m["role"] == "user" and allow_vision and m.get("images"):
            entry["images"] = m["images"]
        history.append(entry)
    return history


def _parse_keep_alive(val: Any) -> Any:
    if val is None:
        return None
    s = str(val).strip()
    if s in ("-1", "0"):
        return int(s)
    return s


def _resolve_runtime_options(settings: dict[str, Any], hw_rx: dict[str, Any]) -> tuple[dict[str, Any], Any]:
    opts: dict[str, Any] = {}
    keep_alive: Any = -1
    if settings.get("auto_optimize", True):
        opts.update(hw_rx["options"])
        keep_alive = _parse_keep_alive(hw_rx.get("keep_alive", "-1"))

    for key, cast in (
        ("num_thread", int),
        ("num_ctx", int),
        ("num_batch", int),
        ("temperature", float),
        ("top_p", float),
        ("top_k", int),
        ("repeat_penalty", float),
        ("num_predict", int),
        ("seed", int),
    ):
        if settings.get(key) is not None:
            opts[key] = cast(settings[key])

    if "num_gpu" in hw_rx["options"] and hw_rx["options"]["num_gpu"] is not None:
        opts["num_gpu"] = hw_rx["options"]["num_gpu"]
    if settings.get("keep_alive") is not None:
        keep_alive = _parse_keep_alive(settings["keep_alive"])
    return opts, keep_alive



# ---- Smart Auto-Escalate & Persistent Memory Endpoints ----

class SmartPrefsReq(BaseModel):
    auto_escalate_mode: str | None = None
    auto_escalate_model: str | None = None
    memory_enabled: bool | None = None
    memory_auto_capture: bool | None = None


class MemoryCreateReq(BaseModel):
    content: str
    category: str = "fact"
    pinned: bool = False


class MemoryUpdateReq(BaseModel):
    content: str | None = None
    category: str | None = None
    pinned: bool | None = None


@app.get("/api/prefs/smart")
async def api_get_smart_prefs() -> dict[str, Any]:
    prefs = smart_router.get_smart_prefs()
    return {
        **prefs,
        "has_gemini_key": bool(advisor.get_gemini_key()),
        "memory_count": len(db.list_memories(limit=500)),
    }


@app.put("/api/prefs/smart")
async def api_put_smart_prefs(req: SmartPrefsReq) -> dict[str, Any]:
    prefs = smart_router.save_smart_prefs(req.model_dump(exclude_none=True))
    return {
        **prefs,
        "has_gemini_key": bool(advisor.get_gemini_key()),
        "memory_count": len(db.list_memories(limit=500)),
    }


@app.get("/api/memories")
async def api_list_memories(q: str = Query(default=""), category: str = Query(default="")) -> dict[str, Any]:
    items = db.list_memories(search=q, category=category)
    return {"memories": items, "count": len(items), "categories": list(memory_store.MEMORY_CATEGORIES)}


@app.post("/api/memories")
async def api_create_memory(req: MemoryCreateReq) -> dict[str, Any]:
    if not req.content.strip():
        raise HTTPException(status_code=400, detail="Memory content cannot be empty")
    cat = req.category.strip().lower()
    if cat not in memory_store.MEMORY_CATEGORIES:
        cat = "fact"
    item = db.add_memory(content=req.content, category=cat, pinned=req.pinned, source="manual")
    return {"memory": item}


@app.patch("/api/memories/{mem_id}")
async def api_update_memory(mem_id: str, req: MemoryUpdateReq) -> dict[str, Any]:
    item = db.update_memory(mem_id, content=req.content, category=req.category, pinned=req.pinned)
    if not item:
        raise HTTPException(status_code=404, detail="Memory not found")
    return {"memory": item}


@app.delete("/api/memories/{mem_id}")
async def api_delete_memory(mem_id: str) -> dict[str, Any]:
    if not db.delete_memory(mem_id):
        raise HTTPException(status_code=404, detail="Memory not found")
    return {"ok": True}



# ---- v10.5.2 Second Opinion, On-Demand Folder RAG, Backup Vault & Quick-Ask ----

class SecondOpinionReq(BaseModel):
    conversation_id: str = ""
    original_content: str
    original_model: str = ""
    user_prompt: str = ""
    target: str = "auto"
    category: str = ""


class FolderIndexReq(BaseModel):
    path: str


class FolderToggleReq(BaseModel):
    active: bool


class QuickAskReq(BaseModel):
    prompt: str
    model: str = "gemma3-1b:latest"


class QuickAskPromoteReq(BaseModel):
    prompt: str
    answer: str
    model: str = "gemma3-1b:latest"


@app.post("/api/chat/second-opinion")
async def api_second_opinion(req: SecondOpinionReq) -> dict[str, Any]:
    target = req.target.strip().lower()
    if target == "auto":
        target = "gemma" if gemini_cloud.is_cloud_gemini(req.original_model) else "gemini"

    cat = (req.category or "").strip().lower()
    if not cat and target.startswith("gemini"):
        auto_check = smart_verify.assess_verification_worth(req.user_prompt, req.original_content, model_name=req.original_model)
        if auto_check:
            cat = auto_check["category"]
    verify_prompt = smart_verify.build_verification_prompt(cat, req.user_prompt, req.original_model, req.original_content)

    if target.startswith("gemini"):
        if not advisor.get_gemini_key():
            raise HTTPException(status_code=400, detail="Add a Gemini API key in Accounts & Cloud to verify with Cloud Gemini.")
        out = ""
        async for chunk in gemini_cloud.stream_gemini_chat(
            "gemini:gemini-3.5-flash-lite",
            [{"role": "user", "content": verify_prompt}],
            web_grounding=(cat not in ("cad_3d", "code", "math_eng")),
            think_param=False,
        ):
            out += (chunk.get("message") or {}).get("content", "")
        return {"ok": True, "reviewer": "Gemini 3.5 Flash-Lite", "content": out.strip() or "(empty response)"}

    local_models = await ollama_client.list_gemma_models()
    if not local_models:
        raise HTTPException(status_code=400, detail="No local Gemma models installed in Ollama.")
    chosen = local_models[0]["name"]
    out = ""
    async for chunk in ollama_client.stream_chat({
        "model": chosen,
        "messages": [{"role": "user", "content": verify_prompt}],
        "stream": True,
        "keep_alive": -1,
        "options": {"num_thread": 3, "num_ctx": 4096},
    }):
        out += (chunk.get("message") or {}).get("content", "")
    return {"ok": True, "reviewer": chosen, "content": out.strip() or "(empty response)"}


@app.get("/api/folders")
async def api_list_folders() -> dict[str, Any]:
    items = folder_rag.list_folders()
    return {"folders": items, "count": len(items)}


@app.post("/api/folders/index")
async def api_index_folder(req: FolderIndexReq) -> dict[str, Any]:
    try:
        meta = await asyncio.to_thread(folder_rag.index_folder, req.path)
        return {"ok": True, "folder": meta}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.patch("/api/folders/{folder_id}")
async def api_toggle_folder(folder_id: str, req: FolderToggleReq) -> dict[str, Any]:
    updated = folder_rag.toggle_folder(folder_id, req.active)
    if not updated:
        raise HTTPException(status_code=404, detail="Folder not found")
    return {"ok": True, "folder": updated}


@app.delete("/api/folders/{folder_id}")
async def api_delete_folder(folder_id: str) -> dict[str, Any]:
    if not folder_rag.delete_folder(folder_id):
        raise HTTPException(status_code=404, detail="Folder not found")
    return {"ok": True}


@app.get("/api/backup/download")
async def api_backup_download() -> Response:
    fname, raw, _manifest = await asyncio.to_thread(backup_vault.create_backup_bytes)
    return Response(
        content=raw,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@app.post("/api/backup/syncthing")
async def api_backup_syncthing() -> dict[str, Any]:
    return await asyncio.to_thread(backup_vault.save_backup_to_syncthing)


@app.post("/api/backup/drive")
async def api_backup_drive() -> dict[str, Any]:
    try:
        return await asyncio.to_thread(backup_vault.upload_backup_to_drive)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/backup/restore")
async def api_backup_restore(file: UploadFile = File(...)) -> dict[str, Any]:
    try:
        raw = await file.read()
        return await asyncio.to_thread(backup_vault.restore_backup_bytes, raw)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/quickask")
async def api_quickask(req: QuickAskReq) -> dict[str, Any]:
    q = req.prompt.strip()
    if not q:
        raise HTTPException(status_code=400, detail="Prompt cannot be empty")
    model = req.model.strip() or "gemma3-1b:latest"
    if gemini_cloud.is_cloud_gemini(model):
        out = ""
        async for chunk in gemini_cloud.stream_gemini_chat(
            model, [{"role": "user", "content": q}], web_grounding=True, think_param=False,
        ):
            out += (chunk.get("message") or {}).get("content", "")
        return {"ok": True, "model": model, "answer": out.strip()}
    # Fallback to first installed local model if requested local model isn't present
    installed = await ollama_client.list_gemma_models()
    names = [m["name"] for m in installed]
    chosen = model if model in names else (names[0] if names else model)
    out = ""
    async for chunk in ollama_client.stream_chat({
        "model": chosen,
        "messages": [{"role": "user", "content": q}],
        "stream": True,
        "keep_alive": -1,
        "options": {"num_thread": 3, "num_ctx": 4096},
    }):
        out += (chunk.get("message") or {}).get("content", "")
    return {"ok": True, "model": chosen, "answer": out.strip()}


@app.post("/api/quickask/promote")
async def api_quickask_promote(req: QuickAskPromoteReq) -> dict[str, Any]:
    title = " ".join(req.prompt.strip().split())[:52] or "Quick-Ask Chat"
    conv = db.create_conversation(model=req.model, title=f"⚡ {title}", tag="General")
    db.add_message(conv["id"], "user", req.prompt, model=req.model)
    if req.answer.strip():
        db.add_message(conv["id"], "assistant", req.answer, model=req.model)
    return {"ok": True, "conversation": conv}



# Active generation cancellation registry (supports instant stop in ALL modes including Deep Agent)
_ACTIVE_CHAT_CANCELS: dict[str, threading.Event] = {}


class StopChatReq(BaseModel):
    conversation_id: str = ""




@app.get("/api/setup/status")
async def api_setup_status() -> dict[str, Any]:
    """Lightweight first-run onboarding check (Ollama status, models, Gemini key, initial preset)."""
    ollama_ok = False
    model_count = 0
    try:
        health = await ollama_client.check_ollama_health()
        ollama_ok = bool(health.get("online"))
        if ollama_ok:
            models = await ollama_client.list_gemma_models()
            model_count = len(models)
    except Exception:
        pass
    has_gemini = bool(advisor.get_gemini_key())
    preset = {}
    preset_path = Path.home() / ".gemma-studio" / "initial_setup.json"
    if preset_path.exists():
        try:
            preset = json.loads(preset_path.read_text(encoding="utf-8"))
        except Exception:
            preset = {}
    return {
        "ok": True,
        "ollama_running": ollama_ok,
        "local_model_count": model_count,
        "has_gemini_key": has_gemini,
        "initial_preset": preset,
        "overnight": sleep_inhibitor.check_overnight_readiness(),
    }


# ===== v10.5.2: Guided First-Run Setup Wizard Endpoints =====
from . import setup_wizard as _setup_wizard  # noqa: E402
from . import rpc_binary_manager as _sw_rpc_bins  # noqa: E402


@app.get("/api/setup/diagnostics")
async def api_setup_diagnostics() -> dict[str, Any]:
    return await asyncio.to_thread(
        _setup_wizard.get_full_diagnostics,
        bool(advisor.get_gemini_key()),
        _sw_rpc_bins.get_binary_status(),
        sleep_inhibitor.check_overnight_readiness(),
    )


@app.post("/api/setup/ollama/install")
async def api_setup_ollama_install() -> dict[str, Any]:
    return await asyncio.to_thread(_setup_wizard.install_ollama)


@app.post("/api/setup/ollama/start")
async def api_setup_ollama_start() -> dict[str, Any]:
    return await asyncio.to_thread(_setup_wizard.start_ollama_service)


@app.post("/api/setup/ollama/url")
async def api_setup_ollama_url(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    url = str((payload or {}).get("ollama_url") or _setup_wizard.DEFAULT_OLLAMA_URL).strip().rstrip("/")
    state = _setup_wizard.save_setup_state({"ollama_url": url})
    status = await asyncio.to_thread(_setup_wizard.check_ollama_binary_and_service, url)
    return {"ok": True, "ollama_url": url, "ollama": status, "setup_state": state}




@app.post("/api/setup/systemd-service")
async def api_setup_systemd_service(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    enable = bool((payload or {}).get("enable", False))
    return await asyncio.to_thread(_setup_wizard.configure_systemd_service, enable)

@app.post("/api/setup/complete")
async def api_setup_complete(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    saved = _setup_wizard.save_setup_state({
        "wizard_completed": bool(p.get("wizard_completed", True)),
        "skipped_steps": list(p.get("skipped_steps") or []),
        "selected_model": str(p.get("selected_model") or ""),
    })
    return {"ok": True, "setup_state": saved}


@app.get("/api/system/overnight")
async def api_overnight_status() -> dict[str, Any]:
    """Return cross-platform sleep/overnight readiness diagnostics."""
    return {"ok": True, **sleep_inhibitor.check_overnight_readiness()}


@app.post("/api/system/overnight/fix")
async def api_overnight_fix() -> dict[str, Any]:
    """Apply safe no-sudo AC auto-suspend fix where supported."""
    return await asyncio.to_thread(sleep_inhibitor.apply_overnight_fix)


@app.post("/api/system/overnight/open-settings")
async def api_overnight_open_settings() -> dict[str, Any]:
    """Open native OS Power Settings panel."""
    return await asyncio.to_thread(sleep_inhibitor.open_power_settings)

@app.post("/api/chat/stop")
async def api_stop_chat(req: StopChatReq) -> dict[str, Any]:
    cid = (req.conversation_id or "").strip()
    stopped = 0
    if cid:
        ev = _ACTIVE_CHAT_CANCELS.get(cid)
        if ev:
            ev.set()
            stopped = 1
    else:
        for ev in list(_ACTIVE_CHAT_CANCELS.values()):
            ev.set()
            stopped += 1
    return {"ok": True, "stopped": stopped}


@app.post("/api/chat")
async def api_chat(req: ChatStreamReq, request: Request) -> StreamingResponse:
    conv = db.get_conversation(req.conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    requested_model = req.model
    active_model = requested_model
    is_cloud = gemini_cloud.is_cloud_gemini(active_model)
    if is_cloud:
        caps = gemini_cloud.get_cloud_capabilities(active_model)
    else:
        try:
            caps = await ollama_client.inspect_model(active_model)
        except Exception:
            caps = {"vision": False, "tools": False, "thinking": False, "thinking_values": []}

    settings = db.get_model_settings(requested_model, tools.ALL_TOOL_IDS)
    hw_rx = hw_optimizer.prescribe_model_options(requested_model, caps, HW_PROFILE, compute_mode=settings.get("compute_mode", "auto"))
    pre_opts, _ = _resolve_runtime_options(settings, hw_rx)

    messages_list = list(conv.get("messages") or [])
    # Evaluate opt-in high-threshold Auto-Escalate to Cloud Gemini (keeps normal/private turns local)
    escalation = smart_router.evaluate_auto_escalation(
        model_name=requested_model,
        caps=caps,
        prompt=req.content or "",
        messages_list=messages_list,
        images=req.images or [],
        runtime_options=pre_opts,
        hw_profile=HW_PROFILE,
        mode_override=req.auto_escalate_override,
    )
    if escalation.get("escalate"):
        active_model = escalation["target_model"]
        is_cloud = True
        caps = gemini_cloud.get_cloud_capabilities(active_model)

    if req.regenerate:
        if db.delete_last_assistant_message(req.conversation_id) and messages_list and messages_list[-1]["role"] == "assistant":
            messages_list.pop()
    else:
        user_images = req.images if caps.get("vision") else []
        user_msg = db.add_message(req.conversation_id, "user", req.content, images=user_images, model=requested_model)
        messages_list.append(user_msg)

        if conv["title"] == "New Chat" and req.content.strip():
            clean_title = " ".join(req.content.strip().split())[:52]
            if len(req.content.strip()) > 52:
                clean_title += "…"
            db.update_conversation(req.conversation_id, title=clean_title, model=req.model)
        elif conv["model"] != req.model:
            db.update_conversation(req.conversation_id, model=req.model)

    effective_agent_mode = (req.agent_mode_override or settings.get("agent_mode", "quick")).strip().lower()
    is_builder = bool(caps.get("tools")) and effective_agent_mode == "builder"
    effective_builder_sub = (req.builder_submode or settings.get("builder_submode") or "software").strip().lower()
    is_deep_agent = bool(caps.get("agentic_capable")) and effective_agent_mode == "agent"

    base_sys = settings.get("system_prompt", "").strip()
    pin = db.get_project_pin(conv.get("tag") or "")
    if pin:
        pin_parts = [f"Folder: {pin['folder_path']}" if pin.get("folder_path") else "", pin.get("notes") or ""]
        pin_line = f"[Project Pin ({conv.get('tag')}): {' — '.join(p for p in pin_parts if p)}]"
        base_sys = f"{base_sys}\n{pin_line}".strip()
    smart_prefs = smart_router.get_smart_prefs()
    auto_captured_mem: dict[str, Any] | None = None
    mem_capable, _mem_reason = memory_store.is_memory_capable(active_model, caps)
    if smart_prefs.get("memory_enabled", True) and mem_capable:
        if (not req.regenerate) and smart_prefs.get("memory_auto_capture", True):
            auto_captured_mem = memory_store.capture_explicit_memory(req.content or "")
        mem_block = memory_store.build_memory_block(req.content or "")
        if mem_block:
            base_sys = f"{base_sys}\n\n{mem_block}".strip() if base_sys else mem_block
    folder_block = folder_rag.build_folder_context_block(req.content or "")
    if folder_block:
        base_sys = f"{base_sys}\n\n{folder_block}".strip() if base_sys else folder_block

    if is_builder:
        _sub_labels = {
            "software": "SOFTWARE & APPS (code, scripts, Android/APKs, debugging, automation)",
            "cad_3d": "3D DESIGN & CAD (OpenSCAD, FreeCAD, STL/3MF, 3D printing tolerances & mounts)",
            "engineering": "ENGINEERING DESIGN (dimensions, schematics, specs, materials, thermal/power math)",
            "home_mockup": "HOME PROJECTS & MOCK-UPS (quick layouts, bills of materials, DIY prototypes & measurements)",
        }
        sub_label = _sub_labels.get(effective_builder_sub, _sub_labels["software"])
        builder_directive = (
            f"BUILDER MODE ACTIVE — FOCUS: {sub_label}. "
            "Act as a practical hands-on builder. Verify dimensions, dependencies, and outputs with your tools before concluding."
        )
        effective_sys = f"{builder_directive}\n\n{base_sys}" if base_sys else builder_directive
    elif is_deep_agent:
        agent_directive = (
            "DEEP AGENT MODE ACTIVE (ACTION & ERRAND AGENT — LEVELS 1-3): You are operating as an autonomous real-world action agent. "
            "Focus on practical errands: finding & comparing live prices, deals, stock, tickets, bookings, reservations, schedules, and reviews; "
            "rendering dynamic JS pages with browser_inspect_page; opening verified links with open_in_browser; planning multi-step bookings with browser_action_plan; "
            "and checking mail/calendar/drive/math. Do NOT build apps, write code, or design 3D files unless explicitly asked. "
            "ANTI-HALLUCINATION RULE (STRICT): Every price, fee, stock status, date, seat tier, or URL MUST come verbatim from a live tool output in THIS run. "
            "Never invent prices, guess links, or claim a purchase completed. "
            "APPROVAL RULES: Non-purchase actions (email_send, calendar_create, browser_open, form_fill, file_write) ask permission ONCE per chat. "
            "ALL purchases, ticket orders, payments, and paid bookings MUST ALWAYS call request_purchase_approval and wait for explicit user confirmation."
        )
        effective_sys = f"{agent_directive}\n\n{base_sys}" if base_sys else agent_directive
    else:
        effective_sys = base_sys

    ollama_messages = _build_ollama_history(
        messages_list,
        effective_sys,
        allow_vision=bool(caps.get("vision")),
    )

    # Zero-Preload Semantic Intent Tool Router: 0 tools loaded on normal chat; auto-detects needed tools & drops them immediately after the task
    active_tool_schemas: list[dict[str, Any]] = []
    if caps.get("tools") and (settings.get("tools_enabled") or is_deep_agent or is_builder):
        web_on = req.web_access_override if req.web_access_override is not None else bool(settings.get("web_access_enabled", True))
        google_on = bool(settings.get("google_suite_enabled", True)) and integrations_google.TOKEN_PATH.exists()
        cad_on = bool(settings.get("cad_tools_enabled", True))
        desktop_on = bool(settings.get("desktop_apps_enabled", True))
        selected_ids = tools.select_tools_for_prompt(
            req.content or "",
            list(settings.get("enabled_tools") or []),
            is_deep_agent=is_deep_agent,
            is_builder=is_builder,
            builder_submode=effective_builder_sub,
            web_on=web_on,
            google_on=google_on,
            cad_on=cad_on,
            desktop_on=desktop_on,
        )
        active_tool_schemas = tools.get_ollama_tool_schemas(selected_ids)

    think_mode = req.thinking_override or settings.get("thinking_mode", "auto")
    if is_deep_agent and caps.get("thinking") and (not req.thinking_override) and think_mode in ("auto", "off"):
        think_mode = "on"
    elif (not is_deep_agent) and caps.get("agentic_capable") and caps.get("thinking") and (not req.thinking_override) and think_mode == "auto":
        think_mode = "off"
    think_param = _resolve_think_param(caps, think_mode)
    runtime_options, keep_alive_val = _resolve_runtime_options(settings, hw_rx)
    # Idle keep-alive used after Deep Agent completes so RAM is automatically returned when idle.
    user_ka_raw = settings.get("keep_alive")
    idle_keep_alive_val = _parse_keep_alive(user_ka_raw) if user_ka_raw is not None else "2m"
    if is_deep_agent or is_builder:
        if settings.get("num_predict") is None:
            runtime_options["num_predict"] = 8192
        # Hold model warm for up to 10m during active multi-step tool chains so slow steps never reload mid-run,
        # unless the user explicitly pinned keep_alive=-1.
        keep_alive_val = -1 if idle_keep_alive_val == -1 else "10m"
        if settings.get("num_ctx") is None and runtime_options.get("num_ctx", 8192) < 12288:
            runtime_options["num_ctx"] = min(12288, int(caps.get("context_length") or 12288))
    max_tool_rounds = 16 if is_deep_agent else (10 if is_builder else 4)
    stream_mode = bool(settings.get("stream_enabled", True))

    async def event_stream() -> AsyncIterator[str]:
        cancel_ev = threading.Event()
        _ACTIVE_CHAT_CANCELS[req.conversation_id] = cancel_ev
        full_content = ""
        full_thinking = ""
        recorded_tool_calls: list[dict[str, Any]] = []
        final_metrics: dict[str, Any] = {}
        t_start = time.perf_counter()
        ttft_ms: int | None = None

        try:
            if escalation.get("escalate"):
                yield f"data: {json.dumps({'type': 'auto_escalated', 'from_model': requested_model, 'to_model': active_model, 'reason': escalation['reason'], 'score': escalation['score'], 'est_tokens': escalation['est_tokens']})}\n\n"
            if auto_captured_mem:
                yield f"data: {json.dumps({'type': 'memory_saved', 'memory': auto_captured_mem})}\n\n"
            if (not req.regenerate) and (req.content or "").strip():
                try:
                    missing_tools = await asyncio.to_thread(integrations_apps.detect_missing_tools_for_prompt, req.content or "")
                    if missing_tools:
                        yield f"data: {json.dumps({'type': 'tool_suggestion', 'tools': missing_tools})}\n\n"
                except Exception:
                    pass
            was_stopped = False
            stuck_tracker = action_agent.StuckLoopTracker(max_repeats=2)
            stuck_hit = False
            for _round in range(max_tool_rounds):
                if cancel_ev.is_set():
                    was_stopped = True
                    break
                if is_deep_agent or is_builder:
                    yield f"data: {json.dumps({'type': 'agent_step', 'step': _round + 1, 'max_steps': max_tool_rounds})}\n\n"
                round_options = dict(runtime_options)
                round_keep_alive = keep_alive_val
                if not is_cloud:
                    round_options, round_keep_alive, _ram_notice = action_agent.apply_ram_throttle(round_options, round_keep_alive)
                    if _ram_notice:
                        yield f"data: {json.dumps({'type': 'ram_throttle', **_ram_notice})}\n\n"
                payload: dict[str, Any] = {
                    "model": active_model,
                    "messages": ollama_messages,
                    "stream": True,
                }
                if round_options:
                    payload["options"] = round_options
                if round_keep_alive is not None:
                    payload["keep_alive"] = round_keep_alive
                if active_tool_schemas:
                    payload["tools"] = active_tool_schemas
                if think_param is not None:
                    payload["think"] = think_param

                round_content = ""
                round_tool_calls: list[dict[str, Any]] = []

                mesh_route = None if is_cloud else await compute_mesh.prepare_smart_route(active_model)
                if mesh_route and _round == 0:
                    yield f"data: {json.dumps({'type': 'mesh_routed', 'node_name': mesh_route['node_name'], 'mode': mesh_route.get('strategy_label') or mesh_route['mode'], 'link_type': mesh_route.get('link_type', ''), 'temp_c': mesh_route.get('temp_c'), 'ram_free_gb': mesh_route.get('ram_free_gb')})}\n\n"
                stream_iter = (
                    gemini_cloud.stream_gemini_chat(
                        active_model,
                        ollama_messages,
                        tool_schemas=active_tool_schemas,
                        web_grounding=bool(req.web_access_override if req.web_access_override is not None else settings.get("web_access_enabled", True)),
                        think_param=think_param,
                        runtime_options=round_options,
                    )
                    if is_cloud
                    else (
                        compute_mesh.stream_mesh_chat(mesh_route, ollama_messages, runtime_options=round_options)
                        if mesh_route
                        else ollama_client.stream_chat(payload)
                    )
                )
                async for chunk in stream_iter:
                    msg = chunk.get("message") or {}
                    t_delta = msg.get("thinking") or ""
                    if t_delta:
                        if ttft_ms is None: ttft_ms = int((time.perf_counter() - t_start) * 1000)
                        full_thinking += t_delta
                        if stream_mode:
                            yield f"data: {json.dumps({'type': 'thinking', 'delta': t_delta})}\n\n"
                    c_delta = msg.get("content") or ""
                    if c_delta:
                        if ttft_ms is None: ttft_ms = int((time.perf_counter() - t_start) * 1000)
                        round_content += c_delta
                        full_content += c_delta
                        if stream_mode:
                            yield f"data: {json.dumps({'type': 'content', 'delta': c_delta})}\n\n"
                    if cancel_ev.is_set():
                        was_stopped = True
                        break
                    if msg.get("tool_calls"):
                        round_tool_calls.extend(msg["tool_calls"])
                    if chunk.get("done"):
                        eval_count = chunk.get("eval_count") or 0
                        eval_duration = chunk.get("eval_duration") or 0
                        prompt_tokens = chunk.get("prompt_eval_count") or 0
                        final_metrics = {
                            "eval_count": eval_count,
                            "tok_per_sec": round(eval_count / (eval_duration / 1e9), 1) if eval_count and eval_duration else None,
                            "prompt_eval_count": prompt_tokens,
                            "num_ctx": runtime_options.get("num_ctx") or caps.get("context_length") or 8192,
                            "ttft_ms": ttft_ms,
                            "done_reason": chunk.get("done_reason") or "",
                        }

                if not stream_mode:
                    if full_thinking:
                        yield f"data: {json.dumps({'type': 'thinking', 'delta': full_thinking})}\n\n"
                    if round_content:
                        yield f"data: {json.dumps({'type': 'content', 'delta': round_content})}\n\n"

                if round_tool_calls:
                    ollama_messages.append({"role": "assistant", "content": round_content, "tool_calls": round_tool_calls})
                    for tc in round_tool_calls:
                        if cancel_ev.is_set():
                            was_stopped = True
                            break
                        fn = tc.get("function") or {}
                        fn_name = fn.get("name", "")
                        fn_args = fn.get("arguments") or {}
                        truncated_err = None
                        if isinstance(fn_args, str):
                            try:
                                fn_args = json.loads(fn_args)
                            except json.JSONDecodeError as _jerr:
                                truncated_err = (
                                    f"Error: Tool call JSON for '{fn_name}' was truncated or malformed "
                                    f"({_jerr.msg}). Retry with shorter file content and ALWAYS place "
                                    "'path' BEFORE 'content'."
                                )
                                fn_args = {}
                        yield f"data: {json.dumps({'type': 'tool_call', 'name': fn_name, 'arguments': fn_args})}\n\n"
                        if truncated_err:
                            result_text = truncated_err
                        else:
                            try:
                                result_text = await asyncio.wait_for(tools.execute_tool(fn_name, fn_args), timeout=45.0)
                            except asyncio.TimeoutError:
                                result_text = (
                                    f"Error: Tool '{fn_name}' timed out after 45s. "
                                    "Try a smaller step or cancel and retry."
                                )
                            except Exception as _texc:
                                result_text = f"Error: Tool '{fn_name}' failed: {_texc}"
                        yield f"data: {json.dumps({'type': 'tool_result', 'name': fn_name, 'result': result_text})}\n\n"
                        recorded_tool_calls.append({"name": fn_name, "arguments": fn_args, "result": result_text})
                        ollama_messages.append({"role": "tool", "name": fn_name, "content": result_text})
                        if is_deep_agent:
                            _stop_loop, _stop_reason = stuck_tracker.record(fn_name, fn_args, result_text)
                            if _stop_loop:
                                stuck_hit = True
                                yield f"data: {json.dumps({'type': 'stuck_loop_cutoff', 'tool': fn_name, 'message': _stop_reason})}\n\n"
                                ollama_messages.append({"role": "user", "content": f"[System cutoff: {_stop_reason} Stop retrying that call and give a concise honest summary of what you found and what blocked it.]"})
                                break
                    if stuck_hit:
                        # Disable further tools and allow ONE final tool-free turn so the user always gets a clear summary
                        active_tool_schemas.clear()
                        stuck_hit = False
                    continue
                break

            if escalation.get("escalate"):
                final_metrics["escalated_from"] = requested_model
                final_metrics["escalation_reason"] = escalation["reason"]
            if (not was_stopped) and (not full_content.strip()) and (not recorded_tool_calls) and full_thinking.strip():
                _reason = str(final_metrics.get("done_reason") or "stream closed early")
                final_metrics["empty_after_thinking"] = True
                _notice = (
                    f"⚠️ **Generation stopped before writing a final answer** (`done_reason: {_reason}`).\n\n"
                    "The model spent its generation budget or stopped mid-thought instead of outputting a reply. "
                    "Your thinking trace is saved above so nothing was lost.\n\n"
                    "**Quick fix:**\n"
                    "- Reply **`Continue from your thinking above and output the final answer only.`**\n"
                    "- Or lower **Think** to **Off / Normal** (or switch the Smart Picker to **Fast / Normal**) for faster replies on this machine."
                )
                full_content = _notice
                yield f"data: {json.dumps({'type': 'content', 'delta': _notice})}\n\n"
            saved_msg = db.add_message(
                req.conversation_id, "assistant", full_content,
                thinking=full_thinking, tool_calls=recorded_tool_calls,
                model=active_model, metrics=final_metrics,
            )
            if was_stopped:
                final_metrics["stopped"] = True
                yield f"data: {json.dumps({'type': 'stopped', 'message': saved_msg, 'metrics': final_metrics})}\n\n"
            else:
                yield f"data: {json.dumps({'type': 'done', 'message': saved_msg, 'metrics': final_metrics})}\n\n"
                if not is_cloud:
                    try:
                        vsug = smart_verify.assess_verification_worth(
                            req.content or "",
                            full_content,
                            thinking_text=full_thinking,
                            tool_calls=recorded_tool_calls,
                            model_name=active_model,
                            eval_count=int(final_metrics.get("eval_count") or 0),
                        )
                        if vsug:
                            vsug["user_prompt"] = (req.content or "")[:2000]
                            vsug["original_model"] = active_model
                            vsug["original_content"] = full_content[:10000]
                            yield f"data: {json.dumps({'type': 'verify_suggestion', 'suggestion': vsug})}\n\n"
                    except Exception:
                        pass
        except asyncio.CancelledError:
            # Browser tab discarded or hard-closed: persist any generated partial output safely
            if (full_content or full_thinking) and req.conversation_id:
                try:
                    db.add_message(
                        req.conversation_id, "assistant", full_content,
                        thinking=full_thinking, tool_calls=recorded_tool_calls,
                        model=active_model, metrics={**final_metrics, "interrupted_client": True},
                    )
                except Exception:
                    pass
            raise
        except Exception as exc:
            yield f"data: {json.dumps({'type': 'error', 'error': str(exc)})}\n\n"
        finally:
            if _ACTIVE_CHAT_CANCELS.get(req.conversation_id) is cancel_ev:
                _ACTIVE_CHAT_CANCELS.pop(req.conversation_id, None)
            sleep_inhibitor.release()
            # After Deep Agent finishes (or is cancelled), lower Ollama keep_alive back to idle policy so RAM frees up.
            if (is_deep_agent or is_builder) and idle_keep_alive_val != -1:
                try:
                    import httpx as _httpx
                    _base = str(getattr(ollama_client, "base_url", "http://127.0.0.1:11434")).rstrip("/")
                    async with _httpx.AsyncClient(timeout=4.0) as _hc:
                        await _hc.post(
                            f"{_base}/api/generate",
                            json={"model": active_model, "prompt": "", "keep_alive": idle_keep_alive_val},
                        )
                except Exception:
                    pass
            # Release ephemeral tool schemas & reclaim any temporary buffers immediately after tool tasks finish
            active_tool_schemas.clear()
            if recorded_tool_calls:
                gc.collect()

    return StreamingResponse(event_stream(), media_type="text/event-stream")


# ---- Static Frontend ----



# ---- v4.1 Warm-Up, Project Pins, Chat Export, Split Compare & DB Optimize ----

class ProjectPinReq(BaseModel):
    tag: str
    folder_path: str = ""
    notes: str = ""


class ExportChatReq(BaseModel):
    target: str = "workspace"  # "workspace" | "download" | "google_docs"


class CompareReq(BaseModel):
    prompt: str
    left_model: str
    right_model: str


class AppendCompareReq(BaseModel):
    prompt: str
    reply: str
    model: str
    metrics: dict[str, Any] = Field(default_factory=dict)


@app.post("/api/models/{model_name:path}/warmup")
async def api_warmup_model(model_name: str) -> dict[str, Any]:
    """Silently preload a local Gemma model into RAM/VRAM on dropdown switch."""
    if gemini_cloud.is_cloud_gemini(model_name):
        return {"ok": True, "skipped": "cloud"}
    settings = db.get_model_settings(model_name, tools.ALL_TOOL_IDS)
    ka = _parse_keep_alive(settings.get("keep_alive", "-1"))
    try:
        client = ollama_client.get_client()
        r = await client.post("/api/generate", json={"model": model_name, "prompt": "", "keep_alive": ka}, timeout=20.0)
        return {"ok": r.status_code == 200, "model": model_name}
    except Exception as exc:
        return {"ok": False, "model": model_name, "error": str(exc)}


@app.get("/api/projects")
async def api_list_projects() -> dict[str, Any]:
    return {"pins": db.list_project_pins()}


@app.put("/api/projects")
async def api_save_project(req: ProjectPinReq) -> dict[str, Any]:
    if not req.tag.strip():
        raise HTTPException(status_code=400, detail="Tag is required")
    return {"pin": db.save_project_pin(req.tag, req.folder_path, req.notes)}


@app.post("/api/db/optimize")
async def api_db_optimize() -> dict[str, Any]:
    return await asyncio.to_thread(db.optimize_db)


@app.post("/api/conversations/{conv_id}/export")
async def api_export_conversation(conv_id: str, req: ExportChatReq = ExportChatReq()) -> dict[str, Any]:
    conv = db.get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    title = conv.get("title") or "Gemma Chat"
    lines = [f"# {title}", f"*Model: {conv.get('model')} · Tag: {conv.get('tag', 'General')}*", ""]
    for m in conv.get("messages") or []:
        who = "You" if m["role"] == "user" else (m.get("model") or "Assistant")
        lines.append(f"## {who}\n\n{m.get('content', '').strip()}\n")
    md_text = "\n".join(lines).strip() + "\n"

    if req.target == "google_docs":
        try:
            res = await asyncio.to_thread(
                integrations_google.execute_google_tool,
                "google_docs_create",
                {"title": title, "content": md_text},
            )
            return {"ok": True, "target": "google_docs", "result": res}
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Google Docs export failed: {exc}") from exc

    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", title).strip("_")[:48] or "gemma_chat"
    filename = f"{slug}_{int(time.time()) % 10000}.md"
    if req.target == "download":
        return {"ok": True, "target": "download", "filename": filename, "markdown": md_text}

    exp_dir = Path.home() / "Workspace" / "Gemma_Exports"
    exp_dir.mkdir(parents=True, exist_ok=True)
    out_path = exp_dir / filename
    out_path.write_text(md_text, encoding="utf-8")
    return {"ok": True, "target": "workspace", "saved_path": str(out_path), "filename": filename}


async def _run_single_compare(model_name: str, prompt: str) -> dict[str, Any]:
    t0 = time.perf_counter()
    ttft_ms: int | None = None
    content = ""
    eval_count = 0
    eval_dur = 0
    try:
        msgs = [{"role": "user", "content": prompt}]
        if gemini_cloud.is_cloud_gemini(model_name):
            stream_iter = gemini_cloud.stream_gemini_chat(model_name, msgs, temperature=0.7)
        else:
            settings = db.get_model_settings(model_name, tools.ALL_TOOL_IDS)
            hw_rx = hw_optimizer.prescribe_model_options(model_name, {}, HW_PROFILE, compute_mode=settings.get("compute_mode", "auto"))
            opts, ka = _resolve_runtime_options(settings, hw_rx)
            payload: dict[str, Any] = {"model": model_name, "messages": msgs, "stream": True, "options": opts}
            if ka is not None:
                payload["keep_alive"] = ka
            stream_iter = ollama_client.stream_chat(payload)
        async for chunk in stream_iter:
            msg = chunk.get("message") or {}
            if msg.get("content"):
                if ttft_ms is None:
                    ttft_ms = int((time.perf_counter() - t0) * 1000)
                content += msg["content"]
            if chunk.get("done"):
                eval_count = int(chunk.get("eval_count") or 0)
                eval_dur = int(chunk.get("eval_duration") or 0)
        elapsed = max(0.05, time.perf_counter() - t0)
        tok_s = round(eval_count / (eval_dur / 1e9), 1) if eval_count and eval_dur else round(max(1, len(content) // 4) / elapsed, 1)
        return {"model": model_name, "content": content.strip(), "metrics": {"ttft_ms": ttft_ms or int(elapsed * 1000), "tokens_per_sec": tok_s, "eval_count": eval_count}}
    except Exception as exc:
        return {"model": model_name, "content": "", "error": str(exc), "metrics": {}}


@app.post("/api/compare")
async def api_compare_models(req: CompareReq) -> dict[str, Any]:
    if not req.prompt.strip():
        raise HTTPException(status_code=400, detail="Prompt is required")
    left, right = await asyncio.gather(
        _run_single_compare(req.left_model, req.prompt),
        _run_single_compare(req.right_model, req.prompt),
    )
    return {"left": left, "right": right}


@app.post("/api/conversations/{conv_id}/append-compare")
async def api_append_compare(conv_id: str, req: AppendCompareReq) -> dict[str, Any]:
    conv = db.get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    db.add_message(conv_id, "user", req.prompt, model=req.model)
    db.add_message(conv_id, "assistant", req.reply, model=req.model, metrics=req.metrics)
    if conv["title"] == "New Chat" and req.prompt.strip():
        clean_title = " ".join(req.prompt.strip().split())[:52]
        db.update_conversation(conv_id, title=clean_title, model=req.model)
    return {"conversation": db.get_conversation(conv_id)}


# ---- v4.4 Online Software Update Rollout ----

class UpdateConfigReq(BaseModel):
    feed_url: str = ""
    auto_check: bool = True


class ApplyUpdateReq(BaseModel):
    download_url: str
    sha256: str = ""


def _load_updater_module():
    import sys as _sys
    app_root = str(Path(__file__).resolve().parent.parent)
    if app_root not in _sys.path:
        _sys.path.insert(0, app_root)
    import gemma_studio_updater as _updater
    return _updater


@app.get("/api/system/updates/config")
async def api_updates_config() -> dict[str, Any]:
    upd = _load_updater_module()
    cfg = await asyncio.to_thread(upd.load_update_config)
    return {"current_version": upd.get_current_version(), **cfg}


@app.put("/api/system/updates/config")
async def api_save_updates_config(req: UpdateConfigReq) -> dict[str, Any]:
    upd = _load_updater_module()
    cfg = await asyncio.to_thread(upd.save_update_config, req.feed_url, req.auto_check)
    return {"ok": True, "current_version": upd.get_current_version(), **cfg}


@app.get("/api/system/updates/check")
async def api_updates_check(feed_url: str | None = None) -> dict[str, Any]:
    upd = _load_updater_module()
    return await asyncio.to_thread(upd.check_for_updates, feed_url)


@app.post("/api/system/updates/apply")
async def api_updates_apply(req: ApplyUpdateReq) -> dict[str, Any]:
    upd = _load_updater_module()
    return await asyncio.to_thread(
        upd.download_and_apply_update,
        req.download_url,
        expected_sha256=req.sha256,
        extra_flags=["--desktop-icon", "--updater-icon"],
    )


@app.post("/api/voice/native/start")
async def api_voice_native_start() -> dict[str, Any]:
    """Start native Linux PipeWire/PulseAudio/ALSA mic capture (WebKitGTK fallback)."""
    return await asyncio.to_thread(voice.start_native_recording)


@app.post("/api/voice/native/stop")
async def api_voice_native_stop(lang: str = "en-US") -> dict[str, Any]:
    """Stop native Linux mic capture and transcribe via Google Speech."""
    return await asyncio.to_thread(voice.stop_native_recording, lang)


# ---- v5.1 Multi-Account Universal Email (IMAP + SMTP) ----

class MailAccountReq(BaseModel):
    id: str = ""
    label: str = ""
    email: str
    username: str = ""
    password: str = ""
    provider: str = "hotmail"
    imap_host: str = ""
    imap_port: int = 993
    smtp_host: str = ""
    smtp_port: int = 587
    use_ssl: bool = True
    test_after_save: bool = False


@app.get("/api/mail/accounts")
async def api_list_mail_accounts() -> dict[str, Any]:
    return {
        "accounts": integrations_mail.list_accounts_public(),
        "presets": integrations_mail.PROVIDER_PRESETS,
    }


@app.post("/api/mail/accounts")
async def api_save_mail_account(req: MailAccountReq) -> dict[str, Any]:
    try:
        saved = await asyncio.to_thread(integrations_mail.upsert_account, req.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    test_res = None
    if req.test_after_save:
        test_res = await asyncio.to_thread(integrations_mail.test_account_connection, saved["id"])
    return {"ok": True, "account": saved, "test": test_res}


@app.delete("/api/mail/accounts/{account_id}")
async def api_delete_mail_account(account_id: str) -> dict[str, Any]:
    removed = await asyncio.to_thread(integrations_mail.delete_account, account_id)
    if not removed:
        raise HTTPException(status_code=404, detail="Email account not found")
    return {"ok": True}


@app.post("/api/mail/accounts/{account_id}/test")
async def api_test_mail_account(account_id: str) -> dict[str, Any]:
    return await asyncio.to_thread(integrations_mail.test_account_connection, account_id)


@app.get("/manifest.webmanifest")
async def pwa_manifest() -> FileResponse:
    return FileResponse(str(FRONTEND_DIR / "manifest.webmanifest"), media_type="application/manifest+json")


@app.get("/sw.js")
async def pwa_service_worker() -> FileResponse:
    return FileResponse(
        str(FRONTEND_DIR / "sw.js"),
        media_type="application/javascript",
        headers={"Service-Worker-Allowed": "/", "Cache-Control": "no-cache"},
    )


@app.get("/api/system/pwa-info")
async def api_system_pwa_info() -> dict[str, Any]:
    """Return LAN & Tailscale HTTPS URLs for installing Gemma Studio on Meta Quest 3/3S and iPhone."""
    import shutil as _sh, subprocess as _sp, json as _json
    from . import profile_sync as _ps
    lan_ip = _ps._detect_lan_ip() if hasattr(_ps, "_detect_lan_ip") else "127.0.0.1"
    ts_dns = None
    ts_ip = None
    if _sh.which("tailscale"):
        try:
            r = _sp.run(["tailscale", "status", "--json"], capture_output=True, text=True, timeout=3)
            if r.returncode == 0:
                tj = _json.loads(r.stdout)
                self_node = tj.get("Self") or {}
                dns = str(self_node.get("DNSName") or "").rstrip(".")
                if dns:
                    ts_dns = dns
                ips = self_node.get("TailscaleIPs") or []
                if ips:
                    ts_ip = str(ips[0])
        except Exception:
            pass
    return {
        "ok": True,
        "version": "10.5.2",
        "lan_url": f"http://{lan_ip}:8420",
        "tailscale_ip_url": f"http://{ts_ip}:8420" if ts_ip else None,
        "tailscale_https_url": f"https://{ts_dns}" if ts_dns else None,
        "tailscale_serve_cmd": "tailscale serve --bg 8420",
        "quest_install_tip": "Open the HTTPS URL in Meta Quest Browser and tap the Install icon in the address bar.",
        "iphone_install_tip": "Open the LAN or HTTPS URL in Safari, tap Share -> Add to Home Screen.",
    }


app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(str(FRONTEND_DIR / "index.html"))


def run() -> None:
    import uvicorn

    host = os.environ.get("GEMMA_STUDIO_HOST", "0.0.0.0")
    port = int(os.environ.get("GEMMA_STUDIO_PORT", "8420"))
    uvicorn.run(app, host=host, port=port, log_level="error", access_log=False, limit_concurrency=16)




@app.get("/api/system/diagnostics")
async def api_system_diagnostics() -> dict[str, Any]:
    """Return non-sensitive local diagnostics text for troubleshooting."""
    try:
        from .. import gemma_studio_updater as _up
    except Exception:
        import gemma_studio_updater as _up  # type: ignore
    text = await asyncio.to_thread(_up.collect_diagnostics)
    ollama = await ollama_client.check_ollama_health()
    return {
        "ok": True,
        "version": _up.get_current_version(),
        "ollama_healthy": bool(ollama.get("ok")),
        "diagnostics": text,
    }


# ===== v8.6.0 Ecosystem: Embedded Node Agent, One-Tap Cluster Pairing, RPC Binaries & Android Contract =====
from . import cluster_pairing as _cluster_pairing
from . import embedded_node as _embedded_node
from . import rpc_binary_manager as _rpc_bins


class LocalNodeConfigReq(BaseModel):
    enabled: bool | None = None
    mode: str | None = None
    name: str | None = None


class ClusterPairCreateReq(BaseModel):
    studio_port: int = 8420
    agent_port: int = 8790
    rpc_port: int = 50052


class ClusterPairConfirmReq(BaseModel):
    pin: str
    name: str = ""
    host: str = ""
    port: int = 8790
    rpc_port: int = 50052
    device_type: str = "desktop"
    link_type: str = "lan"


@app.on_event("startup")
async def _v860_start_embedded_node() -> None:
    try:
        _embedded_node.start_local_node()
    except Exception:
        pass


@app.on_event("shutdown")
async def _v860_stop_embedded_node() -> None:
    try:
        _embedded_node.stop_local_node()
    except Exception:
        pass


@app.get("/api/ecosystem/info")
async def api_ecosystem_info() -> dict[str, Any]:
    _studio_port = _android_companion.get_studio_port()
    return {
        "ecosystem": "gemma-suite",
        "protocol": "1.1",
        "studio_version": APP_VERSION,
        "mdns_service": _android_companion.MDNS_SERVICE,
        "ports": {
            "studio": _studio_port,
            "legacy_studio_fallback": _android_companion.LEGACY_PORT_FALLBACK,
            "probe_order": _android_companion.get_probe_order(_studio_port),
            "node_agent": _android_companion.NODE_AGENT_PORT,
            "rpc_server": _android_companion.RPC_SERVER_PORT,
        },
        "endpoints": {
            "companion_contract": "/api/companion/contract",
            "companion_qr": "/api/companion/qr-payload",
            "pair_create": "/api/cluster/pair/create",
            "pair_confirm": "/api/cluster/pair/confirm",
            "cluster_status": "/api/cluster/status",
            "local_node": "/api/mesh/local-node",
            "binaries_status": "/api/mesh/binaries/status",
            "binaries_install": "/api/mesh/binaries/install",
            "chat": "/api/chat",
            "verify": "/api/verify",
        },
        "android_ready": True,
    }


@app.get("/api/mesh/local-node")
async def api_local_node_status() -> dict[str, Any]:
    return _embedded_node.status()


@app.put("/api/mesh/local-node")
async def api_local_node_update(req: LocalNodeConfigReq) -> dict[str, Any]:
    return _embedded_node.set_local_node_config(enabled=req.enabled, mode=req.mode, name=req.name)


@app.post("/api/cluster/pair/create")
async def api_cluster_pair_create(req: ClusterPairCreateReq) -> dict[str, Any]:
    return _cluster_pairing.create_pairing_session(
        studio_port=req.studio_port,
        agent_port=req.agent_port,
        rpc_port=req.rpc_port,
    )


@app.post("/api/cluster/pair/confirm")
async def api_cluster_pair_confirm(req: ClusterPairConfirmReq, request: Request) -> dict[str, Any]:
    host = req.host.strip() or (request.client.host if request.client else "127.0.0.1")
    return _cluster_pairing.confirm_pairing_request(
        pin=req.pin,
        name=req.name,
        host=host,
        port=req.port,
        rpc_port=req.rpc_port,
        device_type=req.device_type,
        link_type=req.link_type,
    )


@app.get("/api/cluster/status")
async def api_cluster_status() -> dict[str, Any]:
    return _cluster_pairing.get_cluster_status()


@app.get("/api/mesh/binaries/status")
async def api_mesh_binaries_status() -> dict[str, Any]:
    return _rpc_bins.get_binary_status()


@app.post("/api/mesh/binaries/install")
async def api_mesh_binaries_install() -> dict[str, Any]:
    return await asyncio.to_thread(_rpc_bins.install_latest_binaries)


@app.get("/api/mesh/binaries/check-update")
async def api_mesh_binaries_check_update() -> dict[str, Any]:
    return await asyncio.to_thread(_rpc_bins.check_for_updates)


# ===== v8.7.0 Ecosystem Unification: Shared cluster.json, Auto-Router, LAN Model Cache, Inline QR & Unified Updater =====
from fastapi.responses import FileResponse as _FileResponse
from . import auto_router as _auto_router
from . import ecosystem_config as _eco_cfg
from . import lan_model_cache as _lan_cache
from . import unified_updater as _uni_upd


class EcosystemConfigReq(BaseModel):
    update_channel: str | None = None
    default_model: str | None = None
    auto_route_enabled: bool | None = None
    auto_push_thor_updates: bool | None = None


class PushThorUpdateReq(BaseModel):
    host: str
    port: int = 8795
    pair_token: str = ""


@app.get("/api/ecosystem/config")
async def api_ecosystem_config_get() -> dict[str, Any]:
    cfg = _eco_cfg.load_cluster()
    safe = dict(cfg)
    tok = str(safe.pop("pairing_token", "") or "")
    safe["pairing_token_hint"] = f"{tok[:6]}…" if len(tok) >= 6 else ""
    return {"ok": True, "config": safe, "path": str(_eco_cfg.CLUSTER_PATH)}


@app.put("/api/ecosystem/config")
async def api_ecosystem_config_put(req: EcosystemConfigReq) -> dict[str, Any]:
    cfg = _eco_cfg.load_cluster()
    if req.update_channel in ("stable", "beta"):
        cfg["update_channel"] = req.update_channel
    if req.default_model is not None:
        cfg["default_model"] = req.default_model.strip()
    if req.auto_route_enabled is not None:
        cfg["auto_route_enabled"] = bool(req.auto_route_enabled)
    if req.auto_push_thor_updates is not None:
        cfg["auto_push_thor_updates"] = bool(req.auto_push_thor_updates)
    _eco_cfg.save_cluster(cfg)
    return await api_ecosystem_config_get()


@app.get("/api/ecosystem/route-decision")
async def api_ecosystem_route_decision(preferred: str = "auto") -> dict[str, Any]:
    return _auto_router.decide_route(preferred_mode=preferred)


@app.get("/api/ecosystem/models")
async def api_ecosystem_models() -> dict[str, Any]:
    return _lan_cache.list_shared_models()


@app.get("/api/ecosystem/models/{filename}")
async def api_ecosystem_model_download(filename: str) -> Any:
    path = _lan_cache.resolve_model_path(filename)
    if path is None:
        raise HTTPException(status_code=404, detail="GGUF model not found in shared LAN cache.")
    return _FileResponse(path, media_type="application/octet-stream", filename=path.name)


@app.get("/api/ecosystem/updates/status")
async def api_ecosystem_updates_status() -> dict[str, Any]:
    return _uni_upd.check_all_updates()


@app.post("/api/ecosystem/updates/push-thor")
async def api_ecosystem_push_thor(req: PushThorUpdateReq) -> dict[str, Any]:
    return await _uni_upd.push_thor_update(host=req.host, port=req.port, pair_token=req.pair_token)


# ===== v8.7.2: Live Cloud Gemini Model Refresh Endpoints =====
@app.get("/api/gemini/models")
async def api_gemini_models_list() -> dict[str, Any]:
    return gemini_cloud.get_cached_cloud_models()


@app.post("/api/gemini/models/refresh")
async def api_gemini_models_refresh() -> dict[str, Any]:
    return await gemini_cloud.refresh_cloud_models()



# ===== v8.8.0: Universal File Importer (.stl + broad formats) & Full Graceful Shutdown =====
from backend import file_importer as _file_importer  # noqa: E402


@app.get("/api/files/supported")
async def api_files_supported() -> dict[str, Any]:
    return _file_importer.get_supported_summary()


@app.post("/api/files/parse")
async def api_files_parse(file: UploadFile = File(...)) -> dict[str, Any]:
    raw = await file.read()
    max_bytes = 50 * 1024 * 1024  # 50 MB safety cap
    if len(raw) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {max_bytes // (1024 * 1024)} MB import limit.")
    return await asyncio.to_thread(
        _file_importer.parse_uploaded_file,
        file.filename or "attachment",
        raw,
        file.content_type or "",
    )


def _terminate_own_child_processes(timeout: float = 2.0) -> list[int]:
    """Cleanly terminate any child processes spawned by this Gemma Studio backend PID."""
    import os as _os
    import signal as _sig
    import time as _time
    from pathlib import Path as _Path

    my_pid = _os.getpid()
    killed: list[int] = []
    proc_root = _Path("/proc")
    if not proc_root.is_dir():
        return killed
    children: list[int] = []
    for entry in proc_root.iterdir():
        if not entry.name.isdigit():
            continue
        pid = int(entry.name)
        if pid == my_pid:
            continue
        try:
            stat_txt = (entry / "stat").read_text(encoding="utf-8", errors="ignore")
            rparen = stat_txt.rfind(")")
            if rparen == -1:
                continue
            ppid = int(stat_txt[rparen + 2 :].split()[1])
            if ppid == my_pid:
                children.append(pid)
        except Exception:
            continue
    for pid in children:
        try:
            _os.kill(pid, _sig.SIGTERM)
            killed.append(pid)
        except Exception:
            pass
    deadline = _time.monotonic() + timeout
    while _time.monotonic() < deadline:
        alive = []
        for pid in children:
            try:
                _os.kill(pid, 0)
                alive.append(pid)
            except Exception:
                pass
        if not alive:
            break
        _time.sleep(0.1)
    for pid in children:
        try:
            _os.kill(pid, _sig.SIGKILL)
        except Exception:
            pass
    return killed


@app.post("/api/system/shutdown")
async def api_system_shutdown() -> dict[str, Any]:
    """Cleanly stop embedded node, RPC pool, voice, boost, sleep inhibitor, and spawned children."""
    report: dict[str, Any] = {"ok": True, "stopped": []}
    for label, fn in (
        ("boost_restore", lambda: system_boost.restore_boost() if hasattr(system_boost, "restore_boost") else None),
        ("embedded_node", lambda: _embedded_node.stop_local_node()),
        ("rpc_pool", lambda: compute_mesh.stop_rpc_pool()),
        ("voice_capture", lambda: voice.stop_native_recording()),
        ("sleep_inhibitor", lambda: sleep_inhibitor.release()),
    ):
        try:
            fn()
            report["stopped"].append(label)
        except Exception as exc:
            report.setdefault("warnings", []).append(f"{label}: {exc}")
    try:
        report["killed_child_pids"] = _terminate_own_child_processes()
    except Exception as exc:
        report.setdefault("warnings", []).append(f"children: {exc}")
    # Option B: Immediately unload active Ollama models on app close so all RAM returns right away
    try:
        import httpx as _httpx
        _base = str(getattr(ollama_client, "base_url", "http://127.0.0.1:11434")).rstrip("/")
        async with _httpx.AsyncClient(timeout=3.0) as _hc:
            _ps = await _hc.get(f"{_base}/api/ps")
            if _ps.status_code == 200:
                _unloaded = []
                for _m in (_ps.json().get("models") or []):
                    _mn = _m.get("name") or _m.get("model")
                    if _mn:
                        await _hc.post(f"{_base}/api/generate", json={"model": _mn, "prompt": "", "keep_alive": 0})
                        _unloaded.append(_mn)
                report["unloaded_ollama_models"] = _unloaded
    except Exception as _exc:
        report.setdefault("warnings", []).append(f"ollama_unload: {_exc}")
    return report




# ===== v10.5.2: Encrypted Multi-Device Account & Profile Sync Endpoints =====
from . import profile_sync as _profile_sync  # noqa: E402


@app.get("/api/account/status")
async def api_account_status() -> dict[str, Any]:
    return _profile_sync.get_account_status()


@app.post("/api/account/vault/save")
async def api_account_vault_save(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    try:
        return await asyncio.to_thread(
            _profile_sync.save_vault_to_disk,
            str(p.get("account_label") or ""),
            str(p.get("passphrase") or ""),
            p.get("categories"),
            str(p.get("sync_folder") or ""),
            str(advisor.get_gemini_key() or ""),
            _eco_cfg.load_cluster(),
        )
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}


@app.post("/api/account/vault/pull")
async def api_account_vault_pull(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    try:
        return await asyncio.to_thread(
            _profile_sync.pull_and_apply_vault,
            str(p.get("passphrase") or ""),
            p.get("categories"),
            str(p.get("source_path") or ""),
            None,
            bool(p.get("force", False)),
            advisor.save_gemini_key,
            _eco_cfg.save_cluster,
        )
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}


@app.get("/api/account/vault/download")
async def api_account_vault_download():
    if not _profile_sync.VAULT_PATH.is_file():
        raise HTTPException(status_code=404, detail="No profile vault saved yet.")
    from fastapi.responses import FileResponse
    return FileResponse(
        path=str(_profile_sync.VAULT_PATH),
        filename="profile_vault.gsvault",
        media_type="application/octet-stream",
    )


@app.post("/api/account/pair/create")
async def api_account_pair_create(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    try:
        return await asyncio.to_thread(
            _profile_sync.create_clone_session,
            str(p.get("passphrase") or ""),
            str(p.get("account_label") or ""),
            p.get("categories"),
            8420,
            str(advisor.get_gemini_key() or ""),
            _eco_cfg.load_cluster(),
        )
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}


@app.post("/api/account/pair/fetch")
async def api_account_pair_fetch(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    return _profile_sync.redeem_clone_session(str(p.get("code") or ""))


@app.post("/api/account/pair/clone-from-peer")
async def api_account_pair_clone_from_peer(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    try:
        return await asyncio.to_thread(
            _profile_sync.clone_from_peer,
            str(p.get("peer_url") or ""),
            str(p.get("code") or ""),
            str(p.get("passphrase") or ""),
            p.get("categories"),
            True,
            advisor.save_gemini_key,
            _eco_cfg.save_cluster,
        )
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}


@app.post("/api/account/lock")
async def api_account_lock() -> dict[str, Any]:
    return _profile_sync.lock_session()


@app.post("/api/account/unlink")
async def api_account_unlink(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    return _profile_sync.unlink_device(wipe_local_secrets=bool(p.get("wipe_local_secrets", False)))




# ===== v10.5.2: Ollama Keep-Alive Watchdog Endpoints =====
from . import ollama_watchdog as _ollama_watchdog  # noqa: E402


@app.get("/api/ollama/watchdog")
async def api_ollama_watchdog_status() -> dict[str, Any]:
    return _ollama_watchdog.get_status()


@app.post("/api/ollama/watchdog/toggle")
async def api_ollama_watchdog_toggle(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    return _ollama_watchdog.configure_watchdog(
        enabled=p.get("enabled"),
        stop_owned_on_exit=p.get("stop_owned_on_exit"),
    )


@app.post("/api/ollama/watchdog/restart-now")
async def api_ollama_watchdog_restart_now() -> dict[str, Any]:
    return await asyncio.to_thread(_ollama_watchdog.check_and_ensure_once)




# ===== v10.5.2: Universal Cross-OS Connection Doctor Endpoint =====
from . import connection_doctor as _connection_doctor  # noqa: E402


@app.get("/api/system/connection-doctor")
async def api_system_connection_doctor() -> dict[str, Any]:
    state = _setup_wizard.load_setup_state()
    ol_url = str(state.get("ollama_url") or "http://127.0.0.1:11434")
    return await asyncio.to_thread(
        _connection_doctor.run_connection_doctor,
        ol_url,
        _ollama_watchdog.get_status(),
        _profile_sync.get_account_status(),
        _sw_rpc_bins.get_binary_status(),
        bool(advisor.get_gemini_key()),
    )




# ===== v10.5.2: One-Click Sign in with Google, Drive Vault Sync & Quick Pair =====
from . import config_migrator as _config_migrator  # noqa: E402
from . import google_drive_sync as _gdrive_sync  # noqa: E402

try:
    _config_migrator.run_startup_migrations()
except Exception:
    pass



@app.post("/api/account/pair/create-quick")
async def api_account_pair_create_quick(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    return await asyncio.to_thread(
        _profile_sync.create_quick_clone_session,
        str(p.get("account_label") or ""),
        p.get("categories"),
        8420,
        str(advisor.get_gemini_key() or ""),
        _eco_cfg.load_cluster(),
        {"local_storage": p["local_storage"]} if isinstance(p.get("local_storage"), dict) else None,
    )


@app.get("/api/account/google/status")
async def api_account_google_status() -> dict[str, Any]:
    return _gdrive_sync.get_google_status()


@app.post("/api/account/google/client-config")
async def api_account_google_client_config(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    raw = p.get("credentials_json") if "credentials_json" in p else p
    return _gdrive_sync.save_client_config(raw)


@app.post("/api/account/google/start")
async def api_account_google_start(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    return _gdrive_sync.start_google_oauth_flow(
        open_browser=bool(p.get("open_browser", True)),
        gemini_key_cb=lambda: str(advisor.get_gemini_key() or ""),
        cluster_cb=_eco_cfg.load_cluster,
        set_gemini_key_cb=advisor.save_gemini_key,
        save_cluster_cb=_eco_cfg.save_cluster,
    )


@app.post("/api/account/google/sync")
async def api_account_google_sync(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    try:
        return await asyncio.to_thread(
            _gdrive_sync.push_vault_to_google_drive,
            gemini_key=str(advisor.get_gemini_key() or ""),
            cluster_config=_eco_cfg.load_cluster(),
            categories=p.get("categories"),
        )
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@app.post("/api/account/google/pull")
async def api_account_google_pull(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    try:
        return await asyncio.to_thread(
            _gdrive_sync.pull_vault_from_google_drive,
            categories=p.get("categories"),
            set_gemini_key_cb=advisor.save_gemini_key,
            save_cluster_cb=_eco_cfg.save_cluster,
        )
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@app.post("/api/account/google/signout")
async def api_account_google_signout() -> dict[str, Any]:
    return _gdrive_sync.sign_out_google()



@app.put("/api/advisor/config")
async def api_advisor_config_put(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    gkey = str(p.get("gemini_api_key") or p.get("api_key") or "").strip()
    has_key = advisor.save_gemini_key(gkey) if gkey else bool(advisor.get_gemini_key())
    return {"ok": True, "has_key": has_key, "has_gemini_key": has_key}



@app.get("/api/system/os-profiles")
async def api_system_os_profiles() -> dict[str, Any]:
    prof_path = Path(__file__).resolve().parent / "supported-os-profiles.json"
    if prof_path.is_file():
        return json.loads(prof_path.read_text(encoding="utf-8"))
    return {"schema": "gemma-suite-os-profiles/1.0", "profiles": []}



@app.get("/api/account/lan/status")
async def api_account_lan_status() -> dict[str, Any]:
    return _config_migrator.get_lan_readiness()


@app.post("/api/account/lan/enable")
async def api_account_lan_enable() -> dict[str, Any]:
    return await asyncio.to_thread(_config_migrator.enable_lan_sharing)


@app.get("/api/account/pair/discover")
async def api_account_pair_discover() -> dict[str, Any]:
    peers = await asyncio.to_thread(_profile_sync.discover_lan_peers)
    return {"ok": True, "peers": peers}


@app.post("/api/account/pair/confirm")
async def api_account_pair_confirm(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    return _profile_sync.confirm_clone_session(str(p.get("code") or ""), peer_info=p.get("peer_info"), save_cluster_cb=_eco_cfg.save_cluster)


@app.post("/api/system/migrate")
async def api_system_migrate() -> dict[str, Any]:
    return await asyncio.to_thread(_config_migrator.run_startup_migrations)



@app.post("/api/system/cleanup-old-downloads")
async def api_system_cleanup_old_downloads() -> dict[str, Any]:
    return await asyncio.to_thread(_config_migrator.cleanup_old_downloads)


# ===== v10.5.2: Direct Ethernet, Multi-Link Priority/Failover & Smart Role Auto-Assignment =====
from . import network_links as _network_links


@app.get("/api/mesh/direct-ethernet-info")
async def api_mesh_direct_ethernet_info() -> dict[str, Any]:
    return await asyncio.to_thread(_network_links.get_direct_ethernet_info)


@app.get("/api/mesh/link-priority")
async def api_mesh_link_priority(candidates: str = "") -> dict[str, Any]:
    urls = [u.strip() for u in candidates.split(",") if u.strip()]
    return await asyncio.to_thread(_network_links.select_best_link, urls, True)


@app.post("/api/mesh/select-best-link")
async def api_mesh_select_best_link(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    cands = p.get("candidates") or []
    if not isinstance(cands, list):
        cands = []
    probe = bool(p.get("probe", True))
    default_port = int(p.get("default_port") or 8790)
    return await asyncio.to_thread(_network_links.select_best_link, [str(x) for x in cands], probe, default_port)


@app.post("/api/mesh/recommend-role")
async def api_mesh_recommend_role(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    return _network_links.recommend_node_role(
        cpu_cores=int(p.get("cpu_cores") or 0),
        ram_gb=float(p.get("ram_gb") or 0.0),
        has_gpu=bool(p.get("has_gpu", False)),
        link_type=str(p.get("link_type") or "lan"),
        latency_ms=(float(p["latency_ms"]) if p.get("latency_ms") is not None else None),
        is_thin_client=bool(p.get("is_thin_client", False)),
    )



# ===== v10.5.2: Wake-on-LAN, Closet Thermal/Wattage Telemetry, Model Fit Predictor & Live QR SVG =====
from fastapi.responses import Response as _FastAPIResponse
from . import closet_ops as _closet_ops
from . import qr_svg as _qr_svg


@app.post("/api/mesh/wol")
async def api_mesh_wol(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    try:
        return _closet_ops.send_wol_magic_packet(
            mac=str(p.get("mac") or ""),
            broadcast=str(p.get("broadcast") or "255.255.255.255"),
            port=int(p.get("port") or 9),
        )
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@app.post("/api/mesh/node-power")
async def api_mesh_node_power(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    return await asyncio.to_thread(
        _closet_ops.request_node_power_action,
        str(p.get("node_url") or ""),
        str(p.get("action") or "poweroff"),
        3.0,
        str(p.get("token") or ""),
    )


@app.get("/api/mesh/closet-telemetry")
async def api_mesh_closet_telemetry(node_url: str = "", token: str = "") -> dict[str, Any]:
    return await asyncio.to_thread(_closet_ops.poll_closet_node_telemetry, node_url, 2.0, token)


@app.post("/api/mesh/predict-model-fit")
async def api_mesh_predict_model_fit(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    return _closet_ops.predict_model_fit(
        model_params_b=float(p.get("model_params_b") or 4.0),
        quant_bits=float(p.get("quant_bits") or 4.0),
        context_k=float(p.get("context_k") or 8.0),
        nodes=p.get("nodes") if isinstance(p.get("nodes"), list) else [],
    )


@app.get("/api/system/qr-svg")
async def api_system_qr_svg(url: str = "") -> _FastAPIResponse:
    target = str(url or "").strip()[:80]
    if not target:
        return _FastAPIResponse(content="", status_code=400)
    svg = _qr_svg.generate_qr_svg(target, module_px=4, quiet=2)
    return _FastAPIResponse(content=svg, media_type="image/svg+xml", headers={"Cache-Control": "no-cache"})



# ===== v10.5.2: Split-Job Parallel Queue, E-Waste Bootstrap Info & Cluster Topology Map =====
from . import parallel_queue as _parallel_queue


@app.post("/api/mesh/queue/submit")
async def api_mesh_queue_submit(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    return _parallel_queue.submit_job(
        task_type=str(p.get("task_type") or "chat"),
        label=str(p.get("label") or ""),
        nodes=p.get("nodes") if isinstance(p.get("nodes"), list) else [],
    )


@app.post("/api/mesh/queue/complete")
async def api_mesh_queue_complete(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    return _parallel_queue.complete_job(str(p.get("job_id") or ""))


@app.get("/api/mesh/queue/status")
async def api_mesh_queue_status() -> dict[str, Any]:
    return _parallel_queue.get_queue_status()


@app.post("/api/mesh/queue/clear")
async def api_mesh_queue_clear() -> dict[str, Any]:
    return _parallel_queue.clear_queue()


@app.get("/api/mesh/topology")
async def api_mesh_topology() -> dict[str, Any]:
    return _parallel_queue.build_topology_map()


@app.post("/api/mesh/topology")
async def api_mesh_topology_post(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    return await asyncio.to_thread(
        _parallel_queue.build_topology_map,
        str(p.get("host_label") or "Primary Host (:8420)"),
        p.get("nodes") if isinstance(p.get("nodes"), list) else [],
        bool(p.get("probe", False)),
    )


@app.get("/api/mesh/ewaste-bootstrap-info")
async def api_mesh_ewaste_bootstrap_info() -> dict[str, Any]:
    return {
        "ok": True,
        "version": "10.5.2",
        "script": "mesh-node/setup-ewaste-node.sh",
        "cmd": "bash mesh-node/setup-ewaste-node.sh <HOST_IP:8420> <6_DIGIT_PAIR_CODE>",
        "note": "Stripped-down text-only bootstrap to turn any retired 4-8 GB PC or ARM64 board into a headless Gemma compute node.",
    }



from . import beginner_setup as _beginner_setup


@app.get("/api/system/ui-mode")
async def api_system_ui_mode_get() -> dict[str, Any]:
    return _beginner_setup.get_ui_mode()


@app.post("/api/system/ui-mode")
async def api_system_ui_mode_set(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    return _beginner_setup.set_ui_mode(str(p.get("mode") or "pro"))


@app.get("/api/setup/recommend-model")
async def api_setup_recommend_model() -> dict[str, Any]:
    return await asyncio.to_thread(_beginner_setup.recommend_starter_models)


@app.get("/api/setup/add-device-cards")
async def api_setup_add_device_cards(host_ip: str = "", port: int = 8420) -> dict[str, Any]:
    return _beginner_setup.get_add_device_cards(host_ip=host_ip, port=port)


@app.get("/api/setup/firewall-check")
async def api_setup_firewall_check() -> dict[str, Any]:
    return await asyncio.to_thread(_beginner_setup.check_firewall_and_ports)



from . import pro_cluster as _pro_cluster


@app.get("/api/mesh/inventory")
async def api_mesh_inventory_list() -> dict[str, Any]:
    return _pro_cluster.list_inventory()


@app.post("/api/mesh/inventory")
async def api_mesh_inventory_save(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    return _pro_cluster.save_inventory_node(payload or {})


@app.delete("/api/mesh/inventory")
async def api_mesh_inventory_delete(url: str = "") -> dict[str, Any]:
    return _pro_cluster.remove_inventory_node(url)


@app.post("/api/mesh/inventory/reconnect")
async def api_mesh_inventory_reconnect() -> dict[str, Any]:
    return await asyncio.to_thread(_pro_cluster.reconnect_inventory)


@app.post("/api/mesh/benchmark")
async def api_mesh_benchmark(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    nodes = p.get("nodes") if isinstance(p.get("nodes"), list) else None
    return await asyncio.to_thread(_pro_cluster.benchmark_cluster, nodes)


@app.get("/api/mesh/profiles")
async def api_mesh_profiles_list() -> dict[str, Any]:
    return _pro_cluster.list_profiles()


@app.post("/api/mesh/profiles")
async def api_mesh_profiles_save(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    return _pro_cluster.save_profile(
        name=str(p.get("name") or ""),
        node_urls=p.get("node_urls") if isinstance(p.get("node_urls"), list) else [],
        description=str(p.get("description") or ""),
        auto_wake=bool(p.get("auto_wake", False)),
    )


@app.post("/api/mesh/profiles/activate")
async def api_mesh_profiles_activate(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    return await asyncio.to_thread(_pro_cluster.activate_profile, str(p.get("name") or ""))


@app.get("/api/system/diagnostics-bundle")
async def api_system_diagnostics_bundle() -> dict[str, Any]:
    return await asyncio.to_thread(_pro_cluster.build_diagnostics_bundle)


@app.get("/api/system/backup")
async def api_system_backup_export() -> dict[str, Any]:
    return _pro_cluster.export_backup()


@app.post("/api/system/restore")
async def api_system_backup_restore(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    return _pro_cluster.restore_backup(payload or {})


@app.get("/v1/models")
async def api_v1_models() -> dict[str, Any]:
    return await asyncio.to_thread(_pro_cluster.openai_list_models)


@app.post("/v1/chat/completions")
async def api_v1_chat_completions(payload: dict[str, Any] = Body(default={})):
    body = dict(payload or {})
    if not body.get("stream"):
        return await asyncio.to_thread(_pro_cluster.openai_chat_proxy, body)

    req_model = str(body.get("model") or "").strip()
    try:
        installed = [m.get("name") for m in await ollama_client.list_models() if m.get("name")]
    except Exception:
        installed = []
    chosen_model = req_model
    if installed:
        if not chosen_model or chosen_model == "local" or chosen_model not in installed:
            gemma_first = [m for m in installed if "gemma" in m.lower()]
            chosen_model = gemma_first[0] if gemma_first else installed[0]

    oai_msgs = body.get("messages") or []
    ollama_msgs = [
        {"role": str(m.get("role") or "user"), "content": str(m.get("content") or "")}
        for m in oai_msgs if isinstance(m, dict)
    ]
    opts: dict[str, Any] = {}
    if body.get("temperature") is not None:
        opts["temperature"] = float(body["temperature"])
    if body.get("max_tokens") is not None:
        opts["num_predict"] = int(body["max_tokens"])

    ollama_payload: dict[str, Any] = {
        "model": chosen_model or "gemma4:e4b",
        "messages": ollama_msgs,
        "stream": True,
    }
    if opts:
        ollama_payload["options"] = opts

    async def _oai_sse():
        cid = f"chatcmpl-{int(time.time() * 1000)}"
        try:
            async for chunk in ollama_client.stream_chat(ollama_payload):
                msg = chunk.get("message") or {}
                delta: dict[str, Any] = {}
                if msg.get("content"):
                    delta["content"] = msg["content"]
                if msg.get("thinking"):
                    delta["reasoning_content"] = msg["thinking"]
                if delta:
                    ev = {
                        "id": cid,
                        "object": "chat.completion.chunk",
                        "model": ollama_payload["model"],
                        "choices": [{"index": 0, "delta": delta, "finish_reason": None}],
                    }
                    yield f"data: {json.dumps(ev)}\n\n"
                if chunk.get("done"):
                    ev_done = {
                        "id": cid,
                        "object": "chat.completion.chunk",
                        "model": ollama_payload["model"],
                        "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                    }
                    yield f"data: {json.dumps(ev_done)}\n\n"
                    break
        except Exception as exc:
            yield f"data: {json.dumps({'error': {'message': str(exc)}})}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(_oai_sse(), media_type="text/event-stream")



from . import egpu_ops as _egpu_ops


@app.get("/api/egpu/detect")
async def api_egpu_detect() -> dict[str, Any]:
    return await asyncio.to_thread(_egpu_ops.detect_egpus)


@app.post("/api/egpu/layer-split")
async def api_egpu_layer_split(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    return _egpu_ops.compute_vram_weighted_split(
        total_layers=int(p.get("total_layers") or 32),
        nodes=p.get("nodes") if isinstance(p.get("nodes"), list) else [],
    )


@app.post("/api/egpu/fast-lane")
async def api_egpu_fast_lane(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    return _egpu_ops.filter_fast_lane_nodes(p.get("nodes") if isinstance(p.get("nodes"), list) else [])


@app.get("/api/egpu/backend")
async def api_egpu_backend() -> dict[str, Any]:
    return await asyncio.to_thread(_egpu_ops.recommend_compute_backend)


@app.post("/api/egpu/safe-undock")
async def api_egpu_safe_undock() -> dict[str, Any]:
    return await asyncio.to_thread(_egpu_ops.safe_undock_egpu)




from . import compute_balance as _compute_balance


@app.get("/api/compute-balance")
async def api_compute_balance_get() -> dict[str, Any]:
    return _compute_balance.get_balance_prefs()


@app.post("/api/compute-balance")
async def api_compute_balance_set(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    return _compute_balance.save_balance_prefs(payload or {})


@app.post("/api/compute-balance/route")
async def api_compute_balance_route(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    return _compute_balance.decide_balance_route(
        str(p.get("prompt") or ""),
        override=p.get("override"),
        has_attachments=bool(p.get("has_attachments")),
        needs_vision=bool(p.get("needs_vision")),
        token_estimate=int(p.get("token_estimate") or 0),
        local_cluster_online=bool(p.get("local_cluster_online", True)),
        pro_transparency=p.get("pro_transparency"),
    )




from . import swarm_router as _swarm_router


@app.get("/api/swarm/config")
async def api_swarm_config_get() -> dict[str, Any]:
    return _swarm_router.get_swarm_config()


@app.post("/api/swarm/config")
async def api_swarm_config_set(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    return _swarm_router.save_swarm_config(payload or {})


@app.get("/api/swarm/specialties")
async def api_swarm_specialties(model: str = "", vram_gb: float = 0.0) -> dict[str, Any]:
    return {"ok": True, "model": model, "vram_gb": vram_gb, "specialties": _swarm_router.infer_specialties(model, vram_gb)}


@app.post("/api/swarm/plan")
async def api_swarm_plan(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    return _swarm_router.build_plan(
        str(p.get("prompt") or ""),
        nodes=p.get("nodes") if isinstance(p.get("nodes"), list) else None,
        preferred_mode=str(p.get("preferred_mode") or "swarm"),
    )


@app.post("/api/swarm/run")
async def api_swarm_run(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    return await asyncio.to_thread(
        _swarm_router.execute_swarm,
        str(p.get("prompt") or ""),
        p.get("nodes") if isinstance(p.get("nodes"), list) else None,
        str(p.get("preferred_mode") or "swarm"),
    )




from . import android_companion as _android_companion


@app.get("/api/companion/ping")
async def api_companion_ping() -> dict[str, Any]:
    return _android_companion.ping()


@app.get("/api/companion/contract")
async def api_companion_contract(host: str = "", port: int = 0) -> dict[str, Any]:
    return _android_companion.get_contract(host=host or None, port=port or None)


@app.get("/api/companion/qr-payload")
async def api_companion_qr_payload(token: str = "", host: str = "", port: int = 0) -> dict[str, Any]:
    return _android_companion.get_qr_payload(token=token, host=host or None, port=port or None)


@app.get("/api/companion/layout")
async def api_companion_layout(form_factor: str = "phone") -> dict[str, Any]:
    return _android_companion.get_layout_preset(form_factor)


@app.get("/api/companion/power-policy")
async def api_companion_power_get() -> dict[str, Any]:
    return _android_companion.get_power_policy()


@app.post("/api/companion/power-policy")
async def api_companion_power_set(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    return _android_companion.save_power_policy(payload or {})


@app.get("/api/companion/queue")
async def api_companion_queue_list() -> dict[str, Any]:
    return _android_companion.list_offline_queue()


@app.post("/api/companion/queue")
async def api_companion_queue_enqueue(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    return _android_companion.enqueue_offline_turn(payload or {})




from . import token_optimizer as _token_optimizer
from . import workload_tracker as _workload_tracker


@app.get("/api/tokens/metrics")
async def api_tokens_metrics() -> dict[str, Any]:
    return _token_optimizer.get_token_metrics()


@app.post("/api/tokens/optimize")
async def api_tokens_optimize(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    digest = _token_optimizer.pre_digest_text(str(p.get("volatile_context") or ""), max_chars=int(p.get("max_chars") or 2400))
    built = _token_optimizer.build_cache_stable_prompt(
        static_prefix=str(p.get("static_prefix") or ""),
        history=p.get("history") if isinstance(p.get("history"), list) else [],
        volatile_context=digest["digested"],
        user_query=str(p.get("user_query") or ""),
        keep_last_n=int(p.get("keep_last_n") or 6),
    )
    total_saved = digest["saved_tokens"] + built["compression_saved_tokens"]
    if total_saved > 0:
        _token_optimizer.record_usage(compression_saved_tokens=total_saved)
    return {**built, "pre_digest_saved_tokens": digest["saved_tokens"], "total_saved_tokens": total_saved}


@app.post("/api/tokens/cache/lookup")
async def api_tokens_cache_lookup(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    return _token_optimizer.get_cached_response(str(p.get("model") or ""), str(p.get("prompt") or ""), ttl_s=int(p.get("ttl_s") or 86400))


@app.post("/api/tokens/cache/clear")
async def api_tokens_cache_clear() -> dict[str, Any]:
    return _token_optimizer.clear_cache()


@app.get("/api/tokens/kv-quant")
async def api_tokens_kv_quant(ram_gb: float = 16.0) -> dict[str, Any]:
    return _token_optimizer.recommend_kv_quant(ram_gb)


@app.get("/api/tokens/thinking-budget")
async def api_tokens_thinking_budget(task: str = "qa") -> dict[str, Any]:
    return _token_optimizer.recommend_thinking_budget(task)


@app.get("/api/workload/dispersal")
async def api_workload_dispersal(recent_limit: int = 25) -> dict[str, Any]:
    return _workload_tracker.get_dispersal_summary(recent_limit=recent_limit)


@app.post("/api/workload/record")
async def api_workload_record(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    p = payload or {}
    return _workload_tracker.record_workload(
        node=str(p.get("node") or "local-master"),
        model=str(p.get("model") or "local-default"),
        task_label=str(p.get("task_label") or "prompt"),
        mode=str(p.get("mode") or "local"),
        specialty=str(p.get("specialty") or "general"),
        input_tokens=int(p.get("input_tokens") or 0),
        output_tokens=int(p.get("output_tokens") or 0),
        cached_tokens=int(p.get("cached_tokens") or 0),
        latency_ms=float(p.get("latency_ms") or 0.0),
        status=str(p.get("status") or "ok"),
    )



from backend import power_saver as _power_saver


@app.get("/api/power/status")
async def api_power_status() -> dict[str, Any]:
    return _power_saver.get_power_status()


@app.post("/api/power/profile")
async def api_power_profile(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    return _power_saver.set_power_profile(str((payload or {}).get("profile") or "auto"))




# ── v10.5.2 Universal Mesh Fleet Rack & USB Hub Routes ─────────────────────
from . import fleet_rack as _fleet_rack


@app.get("/api/rack/fleet")
async def api_rack_fleet(probe: bool = True) -> dict[str, Any]:
    return _fleet_rack.get_fleet_rack(probe=probe)


@app.get("/api/rack/usb")
async def api_rack_usb() -> dict[str, Any]:
    return _fleet_rack.detect_usb_links()


@app.post("/api/rack/node/{node_id}/action")
async def api_rack_node_action(node_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    return _fleet_rack.node_action(node_id, str(payload.get("action") or ""), payload.get("value"))




@app.get("/updater", response_class=HTMLResponse)
async def serve_updater_ui() -> HTMLResponse:
    p = FRONTEND_DIR / "updater.html"
    if p.is_file():
        return HTMLResponse(p.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>Gemma Studio Updater</h1>", status_code=404)



# === v10.5.2: Task-Aware Model Recommender & Balanced Hardware Auto-Calibrate ===
@app.get("/api/models/smart-recommend")
async def api_smart_recommend(task: str = "chat", profile: str = "normal") -> dict[str, Any]:
    from .smart_tuner import recommend_for_task
    models: list[dict[str, Any]] = []
    try:
        res = await api_models()
        models = list(res.get("models") or []) if isinstance(res, dict) else []
    except Exception:
        models = []
    return recommend_for_task(task=task, models=models, profile=profile)


@app.post("/api/hardware/calibrate-balanced")
async def api_calibrate_balanced() -> dict[str, Any]:
    from .smart_tuner import build_tuning_profiles, detect_host_resources
    hw = detect_host_resources()
    normal = build_tuning_profiles("chat", hw)["normal"]
    return {
        "ok": True,
        "mode": "balanced",
        "hardware": hw,
        "settings": normal,
        "summary": (
            f"Balanced calibration applied: {normal['num_ctx']} ctx, "
            f"{normal['num_thread']} threads, batch {normal['num_batch']}, "
            f"keep-alive {normal['keep_alive']} (~70% RAM budget)."
        ),
    }



# ===== v10.6.0: Action Agent Per-Chat Approvals & Live RAM Status =====

class ActionApprovalReq(BaseModel):
    conversation_id: str
    action_type: str


@app.get("/api/agent/approvals/{conversation_id}")
async def api_get_agent_approvals(conversation_id: str) -> dict[str, Any]:
    return {
        "conversation_id": conversation_id,
        "granted": action_agent.get_chat_approvals(conversation_id),
        "always_gated": sorted(action_agent.ALWAYS_GATE_ACTIONS),
    }


@app.post("/api/agent/approvals")
async def api_grant_agent_approval(req: ActionApprovalReq) -> dict[str, Any]:
    return action_agent.grant_chat_approval(req.conversation_id, req.action_type)


@app.get("/api/system/ram-status")
async def api_system_ram_status() -> dict[str, Any]:
    avail = action_agent.get_ram_available_gb()
    return {
        "ram_available_gb": avail,
        "throttle_tier": (
            "critical" if (avail is not None and avail < 1.5)
            else "low" if (avail is not None and avail < 2.8)
            else "normal"
        ),
    }




# ===== v10.7.0: Playwright Live Browser Helper Endpoints =====

@app.get("/api/action-agent/playwright-status")
async def api_playwright_status() -> dict[str, Any]:
    return action_agent.get_playwright_status()


@app.post("/api/action-agent/playwright-install")
async def api_playwright_install() -> dict[str, Any]:
    return await asyncio.to_thread(action_agent.install_playwright_sync)




# ===== v10.8.0: Universal QR Pairing, Encrypted Recovery Kit, 6-Digit PIN Lock & Auto-Backup =====

class PairRedeemReq(BaseModel):
    code: str

class BackupExportReq(BaseModel):
    passphrase: str = ""

class BackupRestoreReq(BaseModel):
    backup_blob: str
    passphrase: str

class PinReq(BaseModel):
    pin: str

class AutoBackupReq(BaseModel):
    enabled: bool
    interval_days: int = 7


@app.get("/api/pair/universal")
async def api_pair_universal() -> dict[str, Any]:
    return pairing_backup.issue_universal_pair_bundle()


@app.post("/api/pair/redeem")
async def api_pair_redeem(req: PairRedeemReq) -> dict[str, Any]:
    return pairing_backup.redeem_pair_code(req.code)


@app.post("/api/backup/export-kit")
async def api_backup_export_kit(req: BackupExportReq) -> dict[str, Any]:
    try:
        return pairing_backup.export_recovery_kit(req.passphrase)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@app.post("/api/backup/restore-kit")
async def api_backup_restore_kit(req: BackupRestoreReq) -> dict[str, Any]:
    try:
        return pairing_backup.restore_recovery_kit(req.backup_blob, req.passphrase)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@app.get("/api/lock/status")
async def api_lock_status() -> dict[str, Any]:
    return pairing_backup.get_lock_status()


@app.post("/api/lock/set-pin")
async def api_lock_set_pin(req: PinReq) -> dict[str, Any]:
    return pairing_backup.set_local_pin(req.pin)


@app.post("/api/lock/verify-pin")
async def api_lock_verify_pin(req: PinReq) -> dict[str, Any]:
    return pairing_backup.verify_local_pin(req.pin)


@app.post("/api/lock/disable")
async def api_lock_disable(req: PinReq) -> dict[str, Any]:
    return pairing_backup.disable_local_pin(req.pin)


@app.get("/api/backup/auto-config")
async def api_backup_auto_get() -> dict[str, Any]:
    return pairing_backup.get_auto_backup_config()


@app.post("/api/backup/auto-config")
async def api_backup_auto_set(req: AutoBackupReq) -> dict[str, Any]:
    return pairing_backup.set_auto_backup_config(req.enabled, req.interval_days)


@app.post("/api/backup/run-now")
async def api_backup_run_now() -> dict[str, Any]:
    return pairing_backup.run_auto_backup_now()




# === Gemma Studio v12.3.4 + GemmaTurbo OS v4.3.4 Handheld & Accelerator Pool API ===
from . import handheld_bridge as _handheld_bridge


class HandheldModeReq(BaseModel):
    mode: str = Field(..., description="Target GemmaTurbo OS v4 mode: game | workstation | accelerator")


class MeshPushModelReq(BaseModel):
    peer_url: str = Field(..., description="Peer base URL, e.g. http://10.88.0.2:11434")
    model: str = Field("gemma4:e2b", description="Gemma model tag to pull/sync on peer")


@app.get("/api/handheld/status")
async def api_handheld_status() -> dict[str, Any]:
    return _handheld_bridge.get_handheld_status()


@app.post("/api/handheld/mode")
async def api_handheld_mode(req: HandheldModeReq) -> dict[str, Any]:
    return _handheld_bridge.trigger_handheld_mode(req.mode)


@app.get("/api/mesh/accelerator-pool")
async def api_mesh_accelerator_pool() -> dict[str, Any]:
    cfg = compute_mesh.get_mesh_config()
    peers = cfg.get("saved_nodes", []) if isinstance(cfg, dict) else []
    acc_peers = [
        p for p in peers
        if isinstance(p, dict) and (p.get("online") or p.get("role") == "accelerator")
    ]
    return {
        "ok": True,
        "studio_version": "12.3.4",
        "pool_count": len(acc_peers),
        "peers": acc_peers,
        "recommended_local_handheld_models": ["gemma4:e2b", "gemma3:4b-it-q4_K_M"],
    }


@app.post("/api/mesh/push-model")
async def api_mesh_push_model(req: MeshPushModelReq) -> dict[str, Any]:
    model_name = (req.model or "").strip()
    if not any(model_name.lower().startswith(p) for p in ("gemma", "codegemma", "medgemma", "shieldgemma")):
        raise HTTPException(status_code=400, detail="Only Gemma-family models are supported.")
    peer = req.peer_url.rstrip("/")
    if not peer.startswith(("http://", "https://")):
        peer = "http://" + peer
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.post(f"{peer}/api/pull", json={"name": model_name, "stream": False})
            return {"ok": r.status_code < 400, "peer": peer, "model": model_name, "status_code": r.status_code}
    except Exception as exc:
        return {"ok": False, "peer": peer, "model": model_name, "error": str(exc)}




# === Gemma Suite v12.3.4 Tier 1 Ecosystem Routes (Core, A/B Rollback, Calibration, Failover, Fleet Update) ===
from gemma_core import get_suite_contracts as _get_suite_contracts, compute_calibration_profile as _compute_cal, preflight_model_check as _preflight_model
from . import ab_updater as _ab_updater, failover_router as _failover_router, fleet_updater as _fleet_updater


class PreflightReq(BaseModel):
    model: str
    available_ram_gb: float | None = None
    has_online_mesh_peer: bool = False
    installed_models: list[str] = Field(default_factory=list)


class ResolveRouteReq(BaseModel):
    model: str
    peer_url: str = ""
    installed_local_models: list[str] = Field(default_factory=list)
    available_ram_gb: float | None = None


class FleetPushReq(BaseModel):
    sync_ventoy: bool = True
    notify_nodes: bool = True


@app.get("/api/core/contracts")
async def api_core_contracts() -> dict[str, Any]:
    return _get_suite_contracts()


@app.get("/api/system/ab-status")
async def api_ab_status() -> dict[str, Any]:
    return _ab_updater.get_ab_status()


@app.post("/api/system/ab-snapshot")
async def api_ab_snapshot() -> dict[str, Any]:
    return _ab_updater.snapshot_current_slots()


@app.post("/api/system/ab-rollback")
async def api_ab_rollback(target: str = "all") -> dict[str, Any]:
    return _ab_updater.rollback_to_prev(target)


@app.get("/api/calibration/profile")
async def api_calibration_profile() -> dict[str, Any]:
    return _compute_cal()


@app.post("/api/calibration/import-bench")
async def api_calibration_import_bench(bench_report: dict[str, Any]) -> dict[str, Any]:
    return _compute_cal(bench_report)


@app.post("/api/calibration/preflight")
async def api_calibration_preflight(req: PreflightReq) -> dict[str, Any]:
    return _preflight_model(
        req.model,
        available_ram_gb=req.available_ram_gb,
        has_online_mesh_peer=req.has_online_mesh_peer,
        installed_models=req.installed_models,
    )


@app.get("/api/mesh/failover-status")
async def api_mesh_failover_status() -> dict[str, Any]:
    return _failover_router.get_failover_status()


@app.post("/api/mesh/resolve-route")
async def api_mesh_resolve_route(req: ResolveRouteReq) -> dict[str, Any]:
    return await _failover_router.resolve_chat_route(
        req.model,
        peer_url=req.peer_url,
        installed_local_models=req.installed_local_models,
        available_ram_gb=req.available_ram_gb,
    )


@app.get("/api/fleet/update-targets")
async def api_fleet_update_targets() -> dict[str, Any]:
    return _fleet_updater.list_fleet_update_targets()


@app.post("/api/fleet/push-update")
async def api_fleet_push_update(req: FleetPushReq) -> dict[str, Any]:
    return await _fleet_updater.push_fleet_update(sync_ventoy=req.sync_ventoy, notify_nodes=req.notify_nodes)




# === Gemma Suite v12.3.4 + GemmaTurbo OS v4.3.4 Ecosystem Routes ===
from gemma_core import keyring as _fleet_keyring
from . import (
    parallel_swarm as _parallel_swarm,
    session_handoff as _session_handoff,
    inference_governor as _inference_governor,
    wol_coordinator as _wol_coordinator,
)


class StationRedeemReq(BaseModel):
    pin: str


class SwarmDispatchReq(BaseModel):
    tasks: list[dict[str, Any]]
    primary_model: str = "gemma4:e4b"
    accelerator_model: str = "gemma4:e2b"
    dry_run: bool = False


class HandoffExportReq(BaseModel):
    session_id: str
    title: str = "Active Session"
    model: str = "gemma4:e4b"
    mode: str = "builder"
    messages: list[dict[str, Any]] = Field(default_factory=list)


class HandoffPushReq(BaseModel):
    peer_url: str
    bundle: dict[str, Any]


class GovPulseReq(BaseModel):
    state: str = "active"
    relax_sec: float = 5.0


class WolWakeReq(BaseModel):
    mac: str
    broadcast_ip: str = "255.255.255.255"
    port: int = 9
    dry_run: bool = False


class SleepGuardReq(BaseModel):
    client_id: str = "handheld-thor"
    active: bool = True
    ttl_sec: int = 300


@app.get("/api/pairing/fleet-bundle")
async def api_pairing_fleet_bundle() -> dict[str, Any]:
    return {"ok": True, "bundle": _fleet_keyring.ensure_keyring()}


@app.post("/api/pairing/import-bundle")
async def api_pairing_import_bundle(bundle: dict[str, Any]) -> dict[str, Any]:
    return _fleet_keyring.import_keyring(bundle)


@app.get("/api/pairing/station-code")
async def api_pairing_station_code() -> dict[str, Any]:
    return _fleet_keyring.build_station_payload()


@app.post("/api/pairing/redeem-station")
async def api_pairing_redeem_station(req: StationRedeemReq) -> dict[str, Any]:
    return _fleet_keyring.redeem_station_pin(req.pin)


@app.get("/api/mesh/swarm-status")
async def api_mesh_swarm_status() -> dict[str, Any]:
    return _parallel_swarm.get_swarm_status()


@app.post("/api/mesh/swarm-dispatch")
async def api_mesh_swarm_dispatch(req: SwarmDispatchReq) -> dict[str, Any]:
    return await _parallel_swarm.dispatch_parallel_swarm(
        req.tasks,
        primary_model=req.primary_model,
        accelerator_model=req.accelerator_model,
        dry_run=req.dry_run,
    )


@app.get("/api/handoff/sessions")
async def api_handoff_list() -> dict[str, Any]:
    return _session_handoff.list_handoff_sessions()


@app.post("/api/handoff/export")
async def api_handoff_export(req: HandoffExportReq) -> dict[str, Any]:
    return _session_handoff.export_session_delta(
        req.session_id, title=req.title, model=req.model, mode=req.mode, messages=req.messages
    )


@app.post("/api/handoff/import")
async def api_handoff_import(bundle: dict[str, Any]) -> dict[str, Any]:
    return _session_handoff.import_session_delta(bundle)


@app.post("/api/handoff/push")
async def api_handoff_push(req: HandoffPushReq) -> dict[str, Any]:
    return await _session_handoff.push_session_to_peer(req.peer_url, req.bundle)


@app.get("/api/system/governor-status")
async def api_governor_status() -> dict[str, Any]:
    return _inference_governor.get_governor_status()


@app.post("/api/system/governor-pulse")
async def api_governor_pulse(req: GovPulseReq) -> dict[str, Any]:
    return _inference_governor.pulse_inference_governor(req.state, req.relax_sec)


@app.post("/api/mesh/wol-wake")
async def api_mesh_wol_wake(req: WolWakeReq) -> dict[str, Any]:
    return _wol_coordinator.send_wol_magic_packet(req.mac, req.broadcast_ip, req.port, dry_run=req.dry_run)


@app.get("/api/mesh/sleep-guard")
async def api_mesh_sleep_guard_get() -> dict[str, Any]:
    return _wol_coordinator.get_sleep_guard_status()


@app.post("/api/mesh/sleep-guard")
async def api_mesh_sleep_guard_set(req: SleepGuardReq) -> dict[str, Any]:
    return _wol_coordinator.update_sleep_guard(req.client_id, req.active, req.ttl_sec)




# === Gemma Suite v12.3.4 Routes (Live Bench Telemetry, UI Mirror, USB-C Wired Blob Transfer) ===
from gemma_core import ui_mirror as _ui_mirror
from . import bench_live as _bench_live, usb_blob_transfer as _usb_blob_transfer


class BenchIngestReq(BaseModel):
    station_id: str = "bench-station"
    metrics: dict[str, Any] = Field(default_factory=dict)


class BenchSummaryReq(BaseModel):
    metrics: dict[str, Any] = Field(default_factory=dict)
    model: str = "gemma4:e4b"
    use_ollama: bool = True


class BlobTransferReq(BaseModel):
    model: str = "gemma4:e2b"
    peer_ollama_url: str = "http://10.88.0.2:11434"
    dry_run: bool = False


@app.get("/api/ui/mirror")
async def api_ui_mirror_get() -> dict[str, Any]:
    return _ui_mirror.get_ui_mirror()


@app.post("/api/ui/mirror")
async def api_ui_mirror_set(patch: dict[str, Any]) -> dict[str, Any]:
    return _ui_mirror.update_ui_mirror(patch)


@app.post("/api/bench/telemetry/ingest")
async def api_bench_ingest(req: BenchIngestReq) -> dict[str, Any]:
    return _bench_live.ingest_telemetry(req.station_id, req.metrics)


@app.get("/api/bench/telemetry/live")
async def api_bench_live() -> dict[str, Any]:
    return _bench_live.list_live_telemetry()


@app.post("/api/bench/summarize")
async def api_bench_summarize(req: BenchSummaryReq) -> dict[str, Any]:
    return await _bench_live.summarize_bench_report(req.metrics, model=req.model, use_ollama=req.use_ollama)


@app.get("/api/mesh/local-blobs")
async def api_mesh_local_blobs() -> dict[str, Any]:
    return _usb_blob_transfer.list_local_gemma_blobs()


@app.post("/api/mesh/transfer-blob")
async def api_mesh_transfer_blob(req: BlobTransferReq) -> dict[str, Any]:
    return await _usb_blob_transfer.transfer_gemma_blobs_to_peer(
        req.model, peer_ollama_url=req.peer_ollama_url, dry_run=req.dry_run
    )



# === Gemma Suite v12.3.4: Discovery Relay, Repair Ledger + Diff PDF, Unified Doctor & Bundle Manifest ===
from fastapi.responses import Response as _V1231Response
from gemma_core import discovery_relay as _v1231_relay
from gemma_core import doctor as _v1231_doctor
from backend import repair_ledger as _v1231_ledger


@app.get("/api/mesh/discovery/relays")
async def api_mesh_discovery_relays_list() -> dict[str, Any]:
    return _v1231_relay.list_relay_targets()


@app.post("/api/mesh/discovery/relays")
async def api_mesh_discovery_relays_add(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    return _v1231_relay.add_relay_target(
        host=str(payload.get("host") or ""),
        port=int(payload.get("port") or 48420),
        label=str(payload.get("label") or ""),
    )


@app.delete("/api/mesh/discovery/relays/{host}")
async def api_mesh_discovery_relays_remove(host: str) -> dict[str, Any]:
    return _v1231_relay.remove_relay_target(host)


@app.post("/api/mesh/discovery/probe")
async def api_mesh_discovery_probe(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    extra = payload.get("hosts") if isinstance(payload.get("hosts"), list) else []
    timeout = float(payload.get("timeout") or 0.35)
    return await asyncio.to_thread(_v1231_relay.send_unicast_discovery_probe, timeout, extra)


@app.get("/api/bench/ledger")
async def api_bench_ledger_list() -> dict[str, Any]:
    return _v1231_ledger.list_tickets()


@app.post("/api/bench/ledger/snapshot")
async def api_bench_ledger_snapshot(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    return _v1231_ledger.record_snapshot(
        ticket_id=str(payload.get("ticket_id") or ""),
        phase=str(payload.get("phase") or ""),
        metrics=payload.get("metrics") if isinstance(payload.get("metrics"), dict) else payload,
        device_name=str(payload.get("device_name") or ""),
        customer_ref=str(payload.get("customer_ref") or ""),
        notes=str(payload.get("notes") or ""),
    )


@app.get("/api/bench/ledger/{ticket_id}")
async def api_bench_ledger_get(ticket_id: str) -> dict[str, Any]:
    return _v1231_ledger.get_ticket(ticket_id)


@app.get("/api/bench/ledger/{ticket_id}/pdf")
async def api_bench_ledger_pdf(ticket_id: str) -> _V1231Response:
    pdf_bytes, err = await asyncio.to_thread(_v1231_ledger.export_diff_pdf, ticket_id)
    if not pdf_bytes:
        raise HTTPException(status_code=404, detail=err or "Ticket not found.")
    return _V1231Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="repair-diff-{ticket_id}.pdf"'},
    )


@app.get("/api/system/doctor")
async def api_system_doctor() -> dict[str, Any]:
    return await asyncio.to_thread(_v1231_doctor.run_doctor, FRONTEND_DIR.parent)


@app.get("/api/ui/bundle-manifest")
async def api_ui_bundle_manifest() -> dict[str, Any]:
    mp = FRONTEND_DIR / "bundle-manifest.json"
    if not mp.is_file():
        return {"ok": False, "error": "bundle-manifest.json missing"}
    return {"ok": True, **json.loads(mp.read_text(encoding="utf-8"))}



# === Gemma Suite v12.3.4: One-Scan Thin Client QR Onboarding (Meta Quest + iPhone) ===
from fastapi import Request as _V1232Request
from fastapi.responses import HTMLResponse as _V1232HTMLResponse
from gemma_core import keyring as _v1232_keyring
from gemma_core import qr_svg as _v1232_qr
from gemma_core import thin_client_join as _v1232_join


def _v1232_base_url(request: _V1232Request) -> str:
    scheme = request.headers.get("x-forwarded-proto") or request.url.scheme or "http"
    host = request.headers.get("host") or f"{request.url.hostname or '127.0.0.1'}:{request.url.port or 8420}"
    return f"{scheme}://{host}"


@app.get("/join", response_class=_V1232HTMLResponse)
async def page_thin_client_join(request: _V1232Request, pin: str = "", fb: str = "", ts: str = "") -> _V1232HTMLResponse:
    base = _v1232_base_url(request)
    ts_val = ts or _v1233_remote.get_remote_access_config().get("tailscale_url", "")
    return _V1232HTMLResponse(_v1232_join.render_join_page(pin=pin, primary_url=base, fallback_url=fb, tailscale_url=ts_val, version="12.3.4"))


@app.get("/api/join/qr")
async def api_join_qr(request: _V1232Request) -> dict[str, Any]:
    st = _v1232_keyring.build_station_payload()
    base = _v1232_base_url(request)
    join_url = _v1232_join.build_join_url(base, st["pin"], st.get("handheld_fallback_url", ""), st.get("tailscale_url", ""))
    svg = _v1232_qr.generate_qr_svg(join_url, module_px=6, quiet=4)
    return {
        "ok": True,
        "join_url": join_url,
        "pin": st["pin"],
        "expires_in_sec": st["expires_in_sec"],
        "qr_svg": svg,
        "ios_profile_url": f"{base}/api/join/ios-profile.mobileconfig",
    }


@app.get("/pair-qr", response_class=_V1232HTMLResponse)
async def page_pair_qr(request: _V1232Request) -> _V1232HTMLResponse:
    st = _v1232_keyring.build_station_payload()
    base = _v1232_base_url(request)
    join_url = _v1232_join.build_join_url(base, st["pin"], st.get("handheld_fallback_url", ""), st.get("tailscale_url", ""))
    svg = _v1232_qr.generate_qr_svg(join_url, module_px=6, quiet=4)
    return _V1232HTMLResponse(
        _v1232_join.render_pair_qr_card(
            join_url=join_url,
            pin=st["pin"],
            expires_in_sec=st["expires_in_sec"],
            svg_qr=svg,
            title="Scan with Meta Quest or iPhone Camera",
            subtitle="Pull down Quest Quick Settings → QR Scanner, or open iPhone Camera",
        )
    )


@app.get("/api/join/ios-profile.mobileconfig")
async def api_join_ios_mobileconfig(request: _V1232Request, url: str = "") -> _V1231Response:
    base = _v1232_base_url(request)
    target = (url or f"{base}/?paired=1&device=ios").strip()
    if not (target.startswith("http://") or target.startswith("https://")):
        target = f"{base}/?paired=1&device=ios"
    icon_p = FRONTEND_DIR / "icons" / "icon-192.png"
    icon_bytes = icon_p.read_bytes() if icon_p.is_file() else None
    cfg_bytes = _v1232_join.build_ios_mobileconfig(target_url=target, label="Gemma Studio", icon_png_bytes=icon_bytes)
    return _V1231Response(
        content=cfg_bytes,
        media_type="application/x-apple-aspen-config",
        headers={"Content-Disposition": 'attachment; filename="Gemma-Studio-Thin-Client.mobileconfig"'},
    )



# === Gemma Suite v12.3.4: Mobile Delta Sync, Push-to-Mesh Job Handoff, Remote Anywhere & Adaptive Header ===
from gemma_core import remote_access as _v1233_remote
from backend import mobile_bridge as _v1233_mobile


@app.middleware("http")
async def _v1233_mobile_adaptive_middleware(request: _V1232Request, call_next):
    prof = _v1233_mobile.resolve_mobile_profile(request.headers)
    response = await call_next(request)
    if prof["is_mobile"]:
        response.headers["X-Gemma-Mobile-Profile"] = prof["profile"]
        response.headers["X-Gemma-Max-Image-Px"] = str(prof["max_image_px"])
        response.headers["X-Gemma-Recommended-Ctx"] = str(prof["recommended_context"])
    return response


@app.get("/api/mobile/remote-setup")
async def api_mobile_remote_setup_get() -> dict[str, Any]:
    return _v1233_remote.get_remote_access_config()


@app.post("/api/mobile/remote-setup")
async def api_mobile_remote_setup_save(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    return _v1233_remote.save_remote_access_config(
        tailscale_ip=str(payload.get("tailscale_ip") or ""),
        custom_remote_url=str(payload.get("custom_remote_url") or ""),
        port=int(payload.get("port") or 8420),
    )


@app.get("/api/mobile/sync")
async def api_mobile_sync(request: _V1232Request, since: int = 0) -> dict[str, Any]:
    return await asyncio.to_thread(_v1233_mobile.build_mobile_sync_payload, since, dict(request.headers))


@app.get("/api/companion/jobs")
async def api_companion_jobs_list(limit: int = 30) -> dict[str, Any]:
    return _v1233_mobile.list_mobile_jobs(limit=limit)


@app.post("/api/companion/jobs")
async def api_companion_jobs_submit(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    return _v1233_mobile.submit_mobile_job(
        prompt=str(payload.get("prompt") or ""),
        job_type=str(payload.get("job_type") or "builder"),
        model=str(payload.get("model") or "gemma4:e4b"),
        device_id=str(payload.get("device_id") or "android-companion"),
        metadata=payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {},
    )


@app.get("/api/companion/jobs/{job_id}")
async def api_companion_jobs_get(job_id: str) -> dict[str, Any]:
    return _v1233_mobile.get_mobile_job(job_id)


@app.post("/api/companion/jobs/{job_id}/cancel")
async def api_companion_jobs_cancel(job_id: str) -> dict[str, Any]:
    return _v1233_mobile.cancel_mobile_job(job_id)



# =============================================================================
# GEMMA SUITE v12.3.4 — AUTOMATIC DIAGNOSTIC LOGGING & INSTANT BUG REPORTER
# =============================================================================
from fastapi.responses import PlainTextResponse as _V1234PlainTextResponse, JSONResponse as _V1234JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware as _V1234BaseHTTPMiddleware
from gemma_core import debug_logger as _v1234_debug
import time as _v1234_time
import datetime as _v1234_dt

_v1234_debug.install_global_hooks("gemma-studio", "12.3.4")


class _GemmaDebugCaptureMiddleware(_V1234BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        t0 = _v1234_time.perf_counter()
        path = request.url.path
        try:
            response = await call_next(request)
        except Exception as exc:
            _v1234_debug.log_exception(
                exc,
                category="unhandled_http_crash",
                component="gemma-studio",
                detail={"method": request.method, "path": path, "client": request.headers.get("x-gemma-client", "")},
            )
            raise
        if response.status_code >= 400 and not path.startswith("/api/debug/"):
            ms = (_v1234_time.perf_counter() - t0) * 1000.0
            _v1234_debug.log_http_failure(
                request.method,
                path,
                response.status_code,
                latency_ms=ms,
                client=request.headers.get("x-gemma-client", ""),
            )
        return response


app.add_middleware(_GemmaDebugCaptureMiddleware)


@app.get("/api/debug/status")
async def api_debug_status() -> dict[str, Any]:
    return _v1234_debug.get_debug_status()


@app.get("/api/debug/logs")
async def api_debug_logs(limit: int = 100, level: str = "all") -> dict[str, Any]:
    return _v1234_debug.list_logs(limit=limit, level=level)


@app.post("/api/debug/client-error")
async def api_debug_client_error(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    ev = _v1234_debug.log_event(
        level=str(payload.get("level") or "error"),
        category=str(payload.get("category") or "client_error"),
        message=str(payload.get("message") or "Client error"),
        component=str(payload.get("component") or "gemma-studio-ui"),
        detail={
            "url": payload.get("url", ""),
            "source": payload.get("source", ""),
            "line": payload.get("line"),
            "col": payload.get("col"),
            "status": payload.get("status"),
            "user_agent": payload.get("user_agent", ""),
        },
        tb=str(payload.get("stack") or ""),
    )
    return {"ok": True, "event_id": ev["id"]}


@app.post("/api/debug/report")
async def api_debug_report(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    return _v1234_debug.record_bug_report(
        title=str(payload.get("title") or ""),
        description=str(payload.get("description") or ""),
        expected=str(payload.get("expected") or ""),
        category=str(payload.get("category") or "general"),
        severity=str(payload.get("severity") or "error"),
        component=str(payload.get("component") or "gemma-studio"),
        device=str(payload.get("device") or ""),
        extra=payload.get("extra") if isinstance(payload.get("extra"), dict) else None,
    )


@app.get("/api/debug/export")
async def api_debug_export(format: str = "txt", limit: int = 150):
    stamp = _v1234_dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    if format.lower() == "json":
        data = _v1234_debug.build_export_bundle(limit=limit)
        return _V1234JSONResponse(
            content=data,
            headers={"Content-Disposition": f'attachment; filename="gemma-debug-report-{stamp}.json"'},
        )
    txt = _v1234_debug.format_export_text(limit=limit) + "\n\n" + _v1260_rec.collect_full_service_logs()
    return _V1234PlainTextResponse(
        content=txt,
        headers={"Content-Disposition": f'attachment; filename="gemma-debug-report-{stamp}.txt"'},
    )




# =============================================================================
# GEMMA SUITE v12.6.1 — PRIVACY-TIERED DEBUG RECORDER & MASTER .ZIP BUNDLE
# =============================================================================
from backend import debug_recorder as _v1260_rec


@app.get("/api/debug/record/status")
async def api_debug_record_status() -> dict[str, Any]:
    return _v1260_rec.get_status()


@app.post("/api/debug/record/start")
async def api_debug_record_start(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    level = payload.get("level")
    mic = bool(payload.get("mic", True))
    title = str(payload.get("title") or "")
    description = str(payload.get("description") or "")
    base_txt = _v1234_debug.format_export_text(limit=300) if level == "logs_only" else ""
    return await asyncio.to_thread(
        _v1260_rec.start_recording,
        level,
        mic,
        title,
        description,
        base_txt,
    )


@app.post("/api/debug/record/stop")
async def api_debug_record_stop(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    base_txt = _v1234_debug.format_export_text(limit=300)
    return await asyncio.to_thread(
        _v1260_rec.stop_recording,
        base_txt,
        str(payload.get("title") or ""),
        str(payload.get("description") or ""),
    )


@app.post("/api/debug/record/upload")
async def api_debug_record_upload(
    request: Request,
    level: str = "screen_and_mic",
    ext: str = "webm",
    title: str = "",
    description: str = "",
) -> dict[str, Any]:
    blob = await request.body()
    base_txt = _v1234_debug.format_export_text(limit=300)
    return await asyncio.to_thread(
        _v1260_rec.save_uploaded_recording,
        blob,
        level,
        ext,
        base_txt,
        title,
        description,
    )


@app.post("/api/debug/record/open-folder")
async def api_debug_record_open_folder() -> dict[str, Any]:
    return _v1260_rec.open_recordings_folder()


@app.get("/api/debug/replay/status")
async def api_debug_replay_status() -> dict[str, Any]:
    return _v1260_rec.get_replay_status()


@app.post("/api/debug/replay/enable")
async def api_debug_replay_enable(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    return await asyncio.to_thread(
        _v1260_rec.enable_replay_mode,
        str(payload.get("level") or "logs_only"),
        payload.get("target") if isinstance(payload.get("target"), dict) else {},
    )


@app.post("/api/debug/replay/disable")
async def api_debug_replay_disable() -> dict[str, Any]:
    return await asyncio.to_thread(_v1260_rec.disable_replay_mode)


@app.post("/api/debug/replay/save")
async def api_debug_replay_save(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    base_txt = _v1234_debug.format_export_text(limit=300)
    return await asyncio.to_thread(
        _v1260_rec.save_replay_bundle,
        str(payload.get("title") or ""),
        str(payload.get("description") or ""),
        base_txt,
    )


@app.get("/api/debug/mesh/peers")
async def api_debug_mesh_peers() -> dict[str, Any]:
    peers = await asyncio.to_thread(_v1260_rec.discover_mesh_peers)
    return {"ok": True, "peers": peers}


@app.post("/api/debug/mesh/collect")
async def api_debug_mesh_collect(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    base_txt = _v1234_debug.format_export_text(limit=300)
    raw_peers = payload.get("extra_peers")
    extra = [p.strip() for p in str(raw_peers).split(",") if p.strip()] if isinstance(raw_peers, str) else (raw_peers if isinstance(raw_peers, list) else [])
    return await asyncio.to_thread(
        _v1260_rec.collect_mesh_debug_bundle,
        str(payload.get("title") or ""),
        str(payload.get("description") or ""),
        extra,
        base_txt,
    )


@app.post("/api/debug/clear")
async def api_debug_clear() -> dict[str, Any]:
    return _v1234_debug.clear_logs()

# =============================================================================
# GEMMA SUITE v12.3.4 — HIDDEN / OPT-IN EXTERNAL MODEL PROVIDERS (BYO STAGE)
# =============================================================================
from backend import external_providers as _v1234_ext


@app.get("/api/settings/hidden/external-providers")
async def api_hidden_ext_get() -> dict[str, Any]:
    return _v1234_ext.get_public_config()


@app.post("/api/settings/hidden/external-providers")
async def api_hidden_ext_update(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    return _v1234_ext.update_config(payload)


@app.delete("/api/settings/hidden/external-providers/instance/{instance_id}")
async def api_hidden_ext_delete(instance_id: str) -> dict[str, Any]:
    return _v1234_ext.delete_custom_instance(instance_id)


@app.post("/api/settings/hidden/external-providers/test")
async def api_hidden_ext_test(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    return await asyncio.to_thread(_v1234_ext.test_target, str(payload.get("target_id") or ""))


@app.post("/api/settings/hidden/external-providers/chat")
async def api_hidden_ext_chat(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    return await asyncio.to_thread(
        _v1234_ext.poll_external_model,
        str(payload.get("target_id") or ""),
        str(payload.get("prompt") or ""),
        system_prompt=str(payload.get("system_prompt") or ""),
        model_override=str(payload.get("model_override") or ""),
        temperature=float(payload.get("temperature") if payload.get("temperature") is not None else 0.3),
        max_tokens=int(payload.get("max_tokens") or 1024),
    )

if __name__ == "__main__":
    run()


@app.post("/api/system/ram-turbo")
async def api_system_ram_turbo(payload: dict[str, Any] | None = None):
    """Mode-aware Turbo RAM Boost — protects active games & active Ollama models while reclaiming all non-essential RAM."""
    mode = str((payload or {}).get("mode") or "").strip().lower()
    if mode not in ("gaming", "ai", "desktop"):
        mode = ""
    gc.collect()
    helper = Path("/usr/bin/gemmaturbo-ram-turbo")
    if helper.is_file():
        try:
            cmd = [str(helper)] + ([mode] if mode else [])
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=12, check=False)
            data = json.loads(r.stdout or "{}")
            if isinstance(data, dict) and data.get("ok"):
                return data
        except Exception:
            pass
    # Cross-platform fallback (Linux/macOS/Windows): trim Python GC + report MemAvailable
    before_mb = 0
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                before_mb = int(line.split()[1]) // 1024
                break
    except Exception:
        pass
    gc.collect()
    return {
        "ok": True,
        "mode": mode or "ai",
        "before_avail_mb": before_mb,
        "after_avail_mb": before_mb,
        "reclaimed_mb": 0,
        "reclaimed_gb": 0.0,
        "after_avail_gb": round(before_mb / 1024.0, 2),
        "actions": ["python_gc_collect"],
    }
