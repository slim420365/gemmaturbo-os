"""Local 3D CAD integrations (FreeCAD, Blender, OpenSCAD, OrcaSlicer, Tinkercad export) & Autonomous Design Runner."""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import hw_optimizer, ollama_client

CAD_WORKSPACE = Path(
    os.environ.get("GEMMA_CAD_DIR", Path.home() / "Workspace" / "Gemma_CAD")
)

CAD_TOOL_IDS = {
    "cad_freecad_script",
    "cad_blender_script",
    "cad_tinkercad_stage",
    "cad_open_in_app",
}

CAD_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "id": "cad_freecad_script",
        "label": "FreeCAD Headless Macro",
        "category": "cad",
        "description": "Run a FreeCAD Python script headlessly to build parametric .FCStd / .STL / .STEP models.",
        "schema": {
            "type": "function",
            "function": {
                "name": "cad_freecad_script",
                "description": "Execute a FreeCAD Python script headlessly via FreeCADCmd. Use OUTPUT_DIR (pre-injected variable) to save .FCStd, .stl, or .step files.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "project_name": {"type": "string", "description": "Short folder name for the CAD project."},
                        "script": {"type": "string", "description": "Complete FreeCAD Python script using Part/Draft/Mesh modules and saving to OUTPUT_DIR."},
                    },
                    "required": ["project_name", "script"],
                },
            },
        },
    },
    {
        "id": "cad_blender_script",
        "label": "Blender Python 3D Builder",
        "category": "cad",
        "description": "Run a headless Blender bpy Python script to model meshes, export .stl/.glb, or render previews.",
        "schema": {
            "type": "function",
            "function": {
                "name": "cad_blender_script",
                "description": "Execute a Blender Python (bpy) script headlessly (`blender --background --python`). Use OUTPUT_DIR (pre-injected env var) to save .stl, .blend, or .png files.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "project_name": {"type": "string", "description": "Short folder name for the 3D project."},
                        "script": {"type": "string", "description": "Complete Blender bpy Python script."},
                    },
                    "required": ["project_name", "script"],
                },
            },
        },
    },
    {
        "id": "cad_tinkercad_stage",
        "label": "Stage for Tinkercad / OrcaSlicer",
        "category": "cad",
        "description": "List and stage generated .STL / .OBJ / .SVG files cleanly for Tinkercad import or OrcaSlicer.",
        "schema": {
            "type": "function",
            "function": {
                "name": "cad_tinkercad_stage",
                "description": "Inspect generated CAD files in a project folder and stage any .stl/.obj/.svg files into ~/Workspace/Gemma_CAD/Tinkercad_Ready.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "project_name": {"type": "string", "description": "CAD project folder name."}
                    },
                    "required": ["project_name"],
                },
            },
        },
    },
    {
        "id": "cad_open_in_app",
        "label": "Open Model in CAD/Slicer",
        "category": "cad",
        "description": "Open a generated 3D file directly in FreeCAD, Blender, OrcaSlicer, or MeshLab on Fedora.",
        "schema": {
            "type": "function",
            "function": {
                "name": "cad_open_in_app",
                "description": "Launch a generated 3D file in FreeCAD, Blender, OrcaSlicer, or MeshLab.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "app": {"type": "string", "description": "One of: freecad, blender, orcaslicer, meshlab"},
                        "file_path": {"type": "string", "description": "Path inside ~/Workspace/Gemma_CAD."},
                    },
                    "required": ["app", "file_path"],
                },
            },
        },
    },
]


def _has_flatpak(app_id: str) -> bool:
    if not shutil.which("flatpak"):
        return False
    r = subprocess.run(["flatpak", "info", app_id], capture_output=True)
    return r.returncode == 0


def detect_cad_apps() -> dict[str, Any]:
    """Detect installed 3D design & slicing software using the unified 7-layer detector."""
    from . import integrations_apps
    curated = {a["id"]: a for a in integrations_apps.detect_all_apps().get("curated", [])}
    apps_out: dict[str, Any] = {}
    for cid, fallback_lbl in (
        ("freecad", "FreeCAD"),
        ("blender", "Blender"),
        ("orcaslicer", "OrcaSlicer"),
        ("meshlab", "MeshLab"),
        ("openscad", "OpenSCAD"),
    ):
        a = curated.get(cid) or {}
        apps_out[cid] = {
            "installed": bool(a.get("installed")),
            "mode": a.get("mode") or "none",
            "label": a.get("label") or fallback_lbl,
        }
    apps_out["tinkercad"] = {"installed": True, "mode": "web-bridge", "label": "Tinkercad (STL/OBJ Bridge)"}
    return {"workspace_dir": str(CAD_WORKSPACE), "apps": apps_out}


def _safe_project_dir(project_name: str) -> Path:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", (project_name or "gemma_design").strip()).strip("_") or "gemma_design"
    p = CAD_WORKSPACE / slug
    p.mkdir(parents=True, exist_ok=True)
    return p


def _run_freecad_script(project_name: str, script: str) -> str:
    proj_dir = _safe_project_dir(project_name)
    script_file = proj_dir / "build_freecad.py"
    wrapped = (
        "import os, sys\n"
        f"OUTPUT_DIR = {json.dumps(str(proj_dir))}\n"
        "os.makedirs(OUTPUT_DIR, exist_ok=True)\n\n"
        + script
    )
    script_file.write_text(wrapped)

    if _has_flatpak("org.freecad.FreeCAD"):
        cmd = [
            "flatpak", "run",
            f"--filesystem={proj_dir}",
            "--command=FreeCADCmd",
            "org.freecad.FreeCAD",
            str(script_file),
        ]
    elif shutil.which("FreeCADCmd") or shutil.which("freecadcmd"):
        cmd = [shutil.which("FreeCADCmd") or shutil.which("freecadcmd"), str(script_file)]
    else:
        return "FreeCAD is not installed. Install org.freecad.FreeCAD (Flatpak) or freecad RPM."

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        files = [f"{f.name} ({f.stat().st_size:,} B)" for f in sorted(proj_dir.iterdir()) if f.is_file()]
        return (
            f"Exit code: {proc.returncode}\n"
            f"Project dir: {proj_dir}\n"
            f"Files: {', '.join(files)}\n"
            f"STDOUT:\n{proc.stdout[-2500:]}\n"
            f"STDERR:\n{proc.stderr[-1500:]}"
        )
    except subprocess.TimeoutExpired:
        return "FreeCAD script timed out after 180 seconds."
    except Exception as exc:
        return f"FreeCAD execution error: {exc}"


def _run_blender_script(project_name: str, script: str) -> str:
    blender_bin = shutil.which("blender")
    if not blender_bin:
        return "Blender is not installed (run: sudo dnf install blender)."

    proj_dir = _safe_project_dir(project_name)
    script_file = proj_dir / "build_blender.py"
    wrapped = (
        "import os\n"
        f"OUTPUT_DIR = {json.dumps(str(proj_dir))}\n"
        "os.makedirs(OUTPUT_DIR, exist_ok=True)\n\n"
        + script
    )
    script_file.write_text(wrapped)

    env = {**os.environ, "OUTPUT_DIR": str(proj_dir)}
    try:
        proc = subprocess.run(
            [blender_bin, "--background", "--python", str(script_file)],
            capture_output=True,
            text=True,
            timeout=180,
            env=env,
        )
        files = [f"{f.name} ({f.stat().st_size:,} B)" for f in sorted(proj_dir.iterdir()) if f.is_file()]
        return (
            f"Exit code: {proc.returncode}\n"
            f"Project dir: {proj_dir}\n"
            f"Files: {', '.join(files)}\n"
            f"STDOUT:\n{proc.stdout[-2500:]}\n"
            f"STDERR:\n{proc.stderr[-1500:]}"
        )
    except subprocess.TimeoutExpired:
        return "Blender script timed out after 180 seconds."
    except Exception as exc:
        return f"Blender execution error: {exc}"


def _stage_for_tinkercad(project_name: str) -> str:
    proj_dir = _safe_project_dir(project_name)
    stage_dir = CAD_WORKSPACE / "Tinkercad_Ready"
    stage_dir.mkdir(parents=True, exist_ok=True)
    staged = []
    for f in sorted(proj_dir.iterdir()):
        if f.is_file() and f.suffix.lower() in (".stl", ".obj", ".svg", ".3mf"):
            dst = stage_dir / f"{proj_dir.name}_{f.name}"
            shutil.copy2(f, dst)
            staged.append(str(dst))
    if not staged:
        return f"No .stl/.obj/.svg/.3mf files found in {proj_dir} yet."
    return (
        "Staged for Tinkercad (Import -> Choose a file) or OrcaSlicer:\n"
        + "\n".join(f"- {s}" for s in staged)
    )


def _open_in_app(app_name: str, file_path: str) -> str:
    target = Path(file_path).expanduser().resolve()
    cad_root = CAD_WORKSPACE.resolve()
    if cad_root not in target.parents and target != cad_root:
        return f"For safety, only files inside {CAD_WORKSPACE} can be launched."
    if not target.exists():
        return f"File not found: {target}"

    a = (app_name or "").strip().lower()
    if a == "freecad" and _has_flatpak("org.freecad.FreeCAD"):
        cmd = ["flatpak", "run", "org.freecad.FreeCAD", str(target)]
    elif a == "orcaslicer" and _has_flatpak("com.orcaslicer.OrcaSlicer"):
        cmd = ["flatpak", "run", "com.orcaslicer.OrcaSlicer", str(target)]
    elif a == "blender" and shutil.which("blender"):
        cmd = [shutil.which("blender"), str(target)]
    elif a == "meshlab" and shutil.which("meshlab"):
        cmd = [shutil.which("meshlab"), str(target)]
    else:
        return f"App '{app_name}' is not installed or recognized."

    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return f"Launched {target.name} in {app_name}."


def execute_cad_tool(name: str, args: dict[str, Any]) -> str:
    if name == "cad_freecad_script":
        return _run_freecad_script(str(args.get("project_name", "gemma_design")), str(args.get("script", "")))
    if name == "cad_blender_script":
        return _run_blender_script(str(args.get("project_name", "gemma_design")), str(args.get("script", "")))
    if name == "cad_tinkercad_stage":
        return _stage_for_tinkercad(str(args.get("project_name", "gemma_design")))
    if name == "cad_open_in_app":
        return _open_in_app(str(args.get("app", "")), str(args.get("file_path", "")))
    return f"Unknown CAD tool: {name}"


# ---- Autonomous Long-Running 3D Design Loop ----

_JOBS: dict[str, dict[str, Any]] = {}
_JOB_TASKS: dict[str, asyncio.Task[Any]] = {}


def list_design_jobs() -> list[dict[str, Any]]:
    return sorted(_JOBS.values(), key=lambda j: j["created_at"], reverse=True)


def stop_design_job(job_id: str) -> dict[str, Any] | None:
    job = _JOBS.get(job_id)
    if not job:
        return None
    job["stop_requested"] = True
    task = _JOB_TASKS.get(job_id)
    if task and not task.done():
        task.cancel()
    job["status"] = "stopped"
    return job


def _extract_python_code(text: str) -> str:
    m = re.search(r"```(?:python|py)?\n([\s\S]*?)```", text)
    return m.group(1).strip() if m else ""


async def _run_autonomous_job(job_id: str) -> None:
    job = _JOBS[job_id]
    proj_dir = _safe_project_dir(job["project_name"])
    job["output_dir"] = str(proj_dir)
    software = job["software"]  # "freecad" or "blender"
    model = job["model"]
    max_iters = job["max_iterations"]

    hw = hw_optimizer.detect_hardware()
    try:
        caps = await ollama_client.inspect_model(model)
    except Exception:
        caps = {}
    rx = hw_optimizer.prescribe_model_options(model, caps, hw)

    sys_prompt = (
        f"You are an expert 3D CAD engineer working autonomously in {software.upper()} Python. "
        f"Always output a complete, runnable Python script inside a single ```python ... ``` block "
        f"that builds and improves the 3D model and saves both the native file and an exported STL "
        f"to OUTPUT_DIR (e.g. os.path.join(OUTPUT_DIR, 'model_vN.stl')). "
        f"Keep geometry manifold and 3D-printable."
    )

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": sys_prompt},
        {
            "role": "user",
            "content": (
                f"Design brief: {job['brief']}\n"
                f"Target CAD engine: {software}\n"
                f"Iteration 1 of {max_iters}: Write the initial parametric script saving `model_v01.stl` into OUTPUT_DIR."
            ),
        },
    ]

    try:
        for i in range(1, max_iters + 1):
            if job.get("stop_requested"):
                job["status"] = "stopped"
                return
            job["current_iteration"] = i
            job["logs"].append(f"[Iter {i}/{max_iters}] Generating {software} script with {model}…")

            payload: dict[str, Any] = {
                "model": model,
                "messages": messages,
                "stream": True,
                "options": rx["options"],
                "keep_alive": -1,
            }
            reply = ""
            async for chunk in ollama_client.stream_chat(payload):
                reply += (chunk.get("message") or {}).get("content", "")

            messages.append({"role": "assistant", "content": reply})
            code = _extract_python_code(reply)
            if not code:
                job["logs"].append(f"[Iter {i}] No Python code block returned; requesting correction.")
                messages.append(
                    {"role": "user", "content": "Please output a single runnable ```python``` script saving to OUTPUT_DIR."}
                )
                continue

            # Save versioned script
            (proj_dir / f"iter_{i:02d}.py").write_text(code)
            job["logs"].append(f"[Iter {i}] Executing headless {software} build…")
            if software == "blender":
                exec_out = await asyncio.to_thread(_run_blender_script, job["project_name"], code)
            else:
                exec_out = await asyncio.to_thread(_run_freecad_script, job["project_name"], code)

            job["last_output"] = exec_out
            job["logs"].append(f"[Iter {i}] Result: {exec_out.splitlines()[0] if exec_out else 'done'}")

            # Stage latest STL for Tinkercad/OrcaSlicer
            await asyncio.to_thread(_stage_for_tinkercad, job["project_name"])

            if i < max_iters:
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            f"Execution output from iteration {i}:\n{exec_out}\n\n"
                            f"Iteration {i+1} of {max_iters}: Fix any errors, refine dimensions, fillets, clearances, "
                            f"and structural details, and save `model_v{i+1:02d}.stl` to OUTPUT_DIR."
                        ),
                    }
                )
                # Keep context compact across long multi-hour runs (system + initial brief + last 4 turns)
                if len(messages) > 8:
                    messages = messages[:2] + messages[-4:]

        job["status"] = "completed"
        job["logs"].append("Autonomous design run completed.")
    except asyncio.CancelledError:
        job["status"] = "stopped"
    except Exception as exc:
        job["status"] = "error"
        job["logs"].append(f"Error: {exc}")


def start_design_job(
    *,
    project_name: str,
    brief: str,
    model: str,
    software: str = "freecad",
    max_iterations: int = 10,
) -> dict[str, Any]:
    jid = str(uuid.uuid4())[:8]
    job = {
        "id": jid,
        "project_name": project_name or f"design_{jid}",
        "brief": brief,
        "model": model,
        "software": software if software in ("freecad", "blender") else "freecad",
        "max_iterations": max(1, min(200, int(max_iterations))),
        "current_iteration": 0,
        "status": "running",
        "stop_requested": False,
        "output_dir": str(_safe_project_dir(project_name or f"design_{jid}")),
        "last_output": "",
        "logs": ["Queued autonomous 3D design session…"],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    _JOBS[jid] = job
    _JOB_TASKS[jid] = asyncio.create_task(_run_autonomous_job(jid))
    return job
