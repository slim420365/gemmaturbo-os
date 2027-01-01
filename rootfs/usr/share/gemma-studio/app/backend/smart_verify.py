"""Intelligent detector & rubric builder for optional Gemini verification of local LLM outputs."""
from __future__ import annotations

import re
from typing import Any

_RULES: list[tuple[str, str, str, list[str], str]] = [
    (
        "cad_3d",
        "3D CAD / OpenSCAD",
        "High-precision 3D geometry detected. Want Gemini to double-check dimensions, tolerances, manifold errors & printability?",
        [
            r"```(?:openscad|scad)\b",
            r"\b(?:linear_extrude|rotate_extrude|difference|intersection|minkowski|polyhedron|hull)\s*\(",
            r"\b(?:openscad|stl|3mf|step|gcode)\b",
            r"\b(?:cube|cylinder|sphere|translate|rotate)\s*\(",
        ],
        "You are verifying a local LLM's 3D CAD / OpenSCAD / STL output. Check: (1) valid OpenSCAD syntax, (2) millimeter dimensions & wall thickness, (3) bolt/fit clearances & tolerances, (4) watertight manifold geometry (no zero-thickness/coplanar Z-fighting), and (5) 3D printability/overhangs. Summarize pass/issues crisply and give corrected code only if needed.",
    ),
    (
        "diagnostics",
        "Hardware Diagnostics & Repair",
        "Technical repair/hardware guidance detected. Want Gemini to double-check safety caveats, fault steps & part specs?",
        [
            r"\b(?:multimeter|voltage|capacitor|short circuit|mosfet|bios|smartctl|thermal paste|vram|psu|beep code)\b",
            r"\b(?:diagnos|troubleshoot|solder|reflow|reball|continuity)\w*\b",
        ],
        "You are verifying a local LLM's hardware diagnostics / repair advice. Check safety warnings (power/ESD/battery hazards), diagnostic order, voltage/spec accuracy, and missing caveats. Give a concise pass/issues checklist and any corrections.",
    ),
    (
        "code",
        "Code & Scripts",
        "Complex code or script detected. Want Gemini to review for bugs, edge cases & security issues?",
        [
            r"```(?:python|py|bash|sh|powershell|ps1|javascript|js|ts|typescript|cpp|c\+\+|c|rust|go|html|css|json|sql)\b",
            r"\b(?:def |async def |function |subprocess\.|import |class )\b",
        ],
        "You are verifying a local LLM's code/script output. Check for syntax errors, logic bugs, unhandled edge cases, missing imports, security risks, and performance issues. Confirm what looks solid and provide tight fixed snippets only where needed.",
    ),
    (
        "math_eng",
        "Math & Engineering",
        "Calculations or formulas detected. Want Gemini to double-check the math, units & assumptions?",
        [
            r"\$\$[^$]+\$\$",
            r"\b(?:tolerance|torque|watt|amp|ohm|ratio|clearance|stress|volume|surface area)\b",
            r"\b\d+(?:\.\d+)?\s*(?:mm|cm|in|m|v|a|w|mah|wh|ghz|mhz|gb|tb|psi|nm)\b",
        ],
        "You are verifying a local LLM's math/engineering calculations. Recompute every key figure, verify unit conversions and rounding, flag hidden assumptions, and give the corrected final value if anything is off.",
    ),
]


def assess_verification_worth(
    user_prompt: str,
    assistant_content: str,
    thinking_text: str = "",
    tool_calls: list[dict[str, Any]] | None = None,
    model_name: str = "",
    eval_count: int = 0,
) -> dict[str, Any] | None:
    """Return a verification suggestion dict if a local LLM reply warrants optional Gemini review."""
    if str(model_name or "").lower().startswith("gemini:"):
        return None
    content = (assistant_content or "").strip()
    if len(content) < 80:
        return None

    combined = f"{user_prompt or ''}\n{content}".lower()
    t_calls = tool_calls or []

    # 1. Domain-specific high-value patterns first (CAD/STL is top priority!)
    for cat, label, reason, patterns, _rubric in _RULES:
        hits = sum(1 for pat in patterns if re.search(pat, combined, re.I))
        if cat == "cad_3d" and hits >= 2:
            return {"recommended": True, "category": cat, "label": label, "reason": reason}
        if cat == "diagnostics" and hits >= 2 and len(content) >= 240:
            return {"recommended": True, "category": cat, "label": label, "reason": reason}
        if cat == "code" and ("```" in content) and hits >= 1 and len(content) >= 220:
            return {"recommended": True, "category": cat, "label": label, "reason": reason}
        if cat == "math_eng" and hits >= 2 and len(content) >= 200:
            return {"recommended": True, "category": cat, "label": label, "reason": reason}

    # 2. Multi-step Deep Agent / tool run
    if len(t_calls) >= 2:
        return {
            "recommended": True,
            "category": "deep_agent",
            "label": f"Deep Agent ({len(t_calls)} tool steps)",
            "reason": "This reply used multiple tool calls. Want Gemini to double-check the final synthesis and facts?",
        }

    # 3. High-thought / high-intensity local turn
    if len((thinking_text or "").strip()) >= 220 or eval_count >= 350 or len(content) >= 1600:
        return {
            "recommended": True,
            "category": "high_thought",
            "label": "High-Intensity Reply",
            "reason": "Gemma spent substantial reasoning/output on this turn. Want Gemini to double-check it for accuracy?",
        }

    return None


def build_verification_prompt(
    category: str,
    user_prompt: str,
    original_model: str,
    original_content: str,
) -> str:
    """Build a focused Gemini verification prompt tailored to the detected task category."""
    cat = (category or "").strip().lower()
    rubric = (
        "Give a crisp second opinion: confirm what is accurate, point out any errors or missing caveats, "
        "and provide a cleaner correction if needed."
    )
    for r_cat, _label, _reason, _patterns, r_rubric in _RULES:
        if r_cat == cat:
            rubric = r_rubric
            break
    if cat == "deep_agent":
        rubric = (
            "You are verifying a local Deep Agent's multi-step answer. Check whether the conclusions are logical, "
            "flag any unsupported leaps or missing caveats, and summarize pass/issues clearly."
        )
    prompt_ctx = f"Original user prompt:\n{user_prompt.strip()}\n\n" if (user_prompt or "").strip() else ""
    return (
        f"{prompt_ctx}A local AI model ({original_model or 'Gemma'}) produced this response:\n"
        f"---\n{(original_content or '')[:10000]}\n---\n\n{rubric}"
    )
