"""Universal file import & parsing pipeline for Gemma Studio (v8.8.0+).

Supports:
- 3D / CAD: .stl (full binary & ASCII parser: triangles, bounding box in mm,
  signed-tetrahedron volume in cm³, surface area, degenerate count, sample facets),
  .obj, .3mf, .gcode, .scad, .step, .stp, .ply, .svg
- Documents & Office: .pdf (pypdf if available + metadata/text fallback),
  .docx, .xlsx, .pptx, .odt (pure-stdlib ZIP/XML extraction), .rtf
- Structured Data & Notebooks: .json, .csv, .tsv, .ipynb, .xml, .yaml, .yml,
  .toml, .ini, .cfg, .conf, .sql
- Code & Plain Text: wide extension list with UTF-8 / UTF-16 / Latin-1 fallback
- Archives: .zip, .tar, .tar.gz, .tgz (manifest + small text preview)
- Universal Binary Fallback: magic-byte type hint, SHA-256 prefix, printable
  ASCII string summary, and hex header preview so no file is ever silently rejected.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import re
import struct
import tarfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

MAX_TEXT_OUTPUT = 60_000
MAX_PREVIEW_LINES = 80

STL_EXTENSIONS = {".stl"}
CAD_EXTENSIONS = {".stl", ".obj", ".3mf", ".gcode", ".scad", ".step", ".stp", ".ply", ".svg", ".dxf"}
DOC_EXTENSIONS = {".pdf", ".docx", ".xlsx", ".pptx", ".odt", ".rtf", ".doc"}
DATA_EXTENSIONS = {".json", ".jsonl", ".csv", ".tsv", ".ipynb", ".xml", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf", ".sql", ".env"}
CODE_EXTENSIONS = {
    ".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".html", ".htm", ".css",
    ".scss", ".c", ".h", ".cpp", ".hpp", ".cc", ".cs", ".rs", ".go", ".java",
    ".kt", ".kts", ".rb", ".php", ".sh", ".bash", ".zsh", ".bat", ".cmd", ".ps1",
    ".lua", ".r", ".swift", ".m", ".pl", ".makefile", ".cmake", ".gradle",
}
TEXT_EXTENSIONS = {".txt", ".md", ".markdown", ".rst", ".log", ".diff", ".patch", ".nfo", ".tex", ".bib"}
ARCHIVE_EXTENSIONS = {".zip", ".tar", ".gz", ".tgz", ".bz2", ".xz"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tiff", ".tif", ".ico"}

SUPPORTED_CATEGORIES: dict[str, list[str]] = {
    "3d_cad": sorted(CAD_EXTENSIONS),
    "documents": sorted(DOC_EXTENSIONS),
    "structured_data": sorted(DATA_EXTENSIONS),
    "code": sorted(CODE_EXTENSIONS),
    "text": sorted(TEXT_EXTENSIONS),
    "archives": sorted(ARCHIVE_EXTENSIONS),
    "images": sorted(IMAGE_EXTENSIONS),
}


def get_supported_summary() -> dict[str, Any]:
    all_exts = sorted({ext for exts in SUPPORTED_CATEGORIES.values() for ext in exts})
    return {
        "categories": SUPPORTED_CATEGORIES,
        "all_extensions": all_exts,
        "all_files_fallback": True,
        "stl_parser": "binary+ascii",
        "max_text_output": MAX_TEXT_OUTPUT,
    }


def _decode_bytes(data: bytes) -> str:
    if data.startswith(b"\xff\xfe") or data.startswith(b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    if data.startswith(b"\xef\xbb\xbf"):
        return data.decode("utf-8-sig", errors="replace")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1", errors="replace")


def _truncate(text: str, limit: int = MAX_TEXT_OUTPUT) -> tuple[str, bool]:
    if len(text) <= limit:
        return text, False
    return text[:limit] + f"\n\n... [truncated at {limit:,} characters]", True


def _vec_sub(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _vec_cross(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _vec_dot(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _vec_len(a: tuple[float, float, float]) -> float:
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def _is_binary_stl(data: bytes) -> bool:
    if len(data) < 84:
        return False
    tri_count = struct.unpack_from("<I", data, 80)[0]
    expected_len = 84 + tri_count * 50
    if expected_len == len(data):
        return True
    # Check if header looks ASCII (contains 'facet' and 'vertex')
    head = data[: min(len(data), 4096)].lower()
    if b"solid" in head[:80] and b"facet" in head and b"vertex" in head:
        return False
    return b"\x00" in head


def parse_stl_bytes(data: bytes, filename: str) -> tuple[str, dict[str, Any]]:
    """Parse both Binary and ASCII STL files into rich geometry & print metadata."""
    is_bin = _is_binary_stl(data)
    min_x = min_y = min_z = float("inf")
    max_x = max_y = max_z = float("-inf")
    volume_mm3 = 0.0
    surface_mm2 = 0.0
    degenerate = 0
    tri_count = 0
    sample_facets: list[str] = []
    header_text = ""

    def _accumulate(v1: tuple[float, float, float], v2: tuple[float, float, float], v3: tuple[float, float, float]) -> None:
        nonlocal min_x, min_y, min_z, max_x, max_y, max_z, volume_mm3, surface_mm2, degenerate, tri_count
        tri_count += 1
        for vx, vy, vz in (v1, v2, v3):
            if vx < min_x: min_x = vx
            if vy < min_y: min_y = vy
            if vz < min_z: min_z = vz
            if vx > max_x: max_x = vx
            if vy > max_y: max_y = vy
            if vz > max_z: max_z = vz
        e1 = _vec_sub(v2, v1)
        e2 = _vec_sub(v3, v1)
        area = 0.5 * _vec_len(_vec_cross(e1, e2))
        if area <= 1e-12:
            degenerate += 1
        surface_mm2 += area
        volume_mm3 += _vec_dot(v1, _vec_cross(v2, v3)) / 6.0
        if len(sample_facets) < 5:
            sample_facets.append(
                f"  tri {tri_count}: "
                f"({v1[0]:.2f}, {v1[1]:.2f}, {v1[2]:.2f}) -> "
                f"({v2[0]:.2f}, {v2[1]:.2f}, {v2[2]:.2f}) -> "
                f"({v3[0]:.2f}, {v3[1]:.2f}, {v3[2]:.2f})"
            )

    if is_bin:
        raw_header = data[:80].split(b"\x00", 1)[0]
        header_text = raw_header.decode("ascii", errors="replace").strip()
        declared_tris = struct.unpack_from("<I", data, 80)[0]
        max_possible = max(0, (len(data) - 84) // 50)
        count = min(declared_tris, max_possible)
        offset = 84
        for _ in range(count):
            # 12 floats: normal(3), v1(3), v2(3), v3(3) + uint16 attr
            vals = struct.unpack_from("<12fH", data, offset)
            offset += 50
            v1 = (vals[3], vals[4], vals[5])
            v2 = (vals[6], vals[7], vals[8])
            v3 = (vals[9], vals[10], vals[11])
            _accumulate(v1, v2, v3)
        fmt = "binary"
    else:
        text = _decode_bytes(data)
        first_line = text.splitlines()[0].strip() if text.splitlines() else ""
        header_text = first_line
        verts: list[tuple[float, float, float]] = []
        v_pat = re.compile(
            r"vertex\s+([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)\s+"
            r"([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)\s+"
            r"([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)"
        )
        for m in v_pat.finditer(text):
            verts.append((float(m.group(1)), float(m.group(2)), float(m.group(3))))
            if len(verts) == 3:
                _accumulate(verts[0], verts[1], verts[2])
                verts.clear()
        fmt = "ascii"

    if tri_count == 0:
        meta = {"kind": "stl", "format": fmt, "triangles": 0}
        return (
            f"[STL 3D Model: {filename}]\n"
            f"Format: {fmt.upper()} STL\n"
            f"File size: {len(data):,} bytes\n"
            f"Warning: No valid triangles could be parsed.",
            meta,
        )

    size_x = max_x - min_x
    size_y = max_y - min_y
    size_z = max_z - min_z
    vol_cm3 = abs(volume_mm3) / 1000.0
    area_cm2 = surface_mm2 / 100.0

    meta = {
        "kind": "stl",
        "format": fmt,
        "triangles": tri_count,
        "degenerate_triangles": degenerate,
        "bbox_mm": {"x": round(size_x, 3), "y": round(size_y, 3), "z": round(size_z, 3)},
        "min_mm": {"x": round(min_x, 3), "y": round(min_y, 3), "z": round(min_z, 3)},
        "max_mm": {"x": round(max_x, 3), "y": round(max_y, 3), "z": round(max_z, 3)},
        "volume_cm3": round(vol_cm3, 3),
        "surface_area_cm2": round(area_cm2, 3),
    }

    lines = [
        f"[STL 3D Model: {filename}]",
        f"Format: {fmt.upper()} STL | File size: {len(data):,} bytes",
        f"Header: {header_text or '(empty)'}",
        f"Triangles: {tri_count:,} (degenerate/zero-area: {degenerate:,})",
        f"Dimensions (mm): X = {size_x:.2f} mm, Y = {size_y:.2f} mm, Z = {size_z:.2f} mm",
        f"Bounds min (mm): ({min_x:.2f}, {min_y:.2f}, {min_z:.2f})",
        f"Bounds max (mm): ({max_x:.2f}, {max_y:.2f}, {max_z:.2f})",
        f"Estimated Volume: {vol_cm3:.2f} cm³ (signed tetrahedron sum; assumes watertight mesh)",
        f"Surface Area: {area_cm2:.2f} cm² ({surface_mm2:,.1f} mm²)",
        f"Sample Facets (first {len(sample_facets)}):",
        *sample_facets,
    ]
    if fmt == "ascii":
        preview_lines = _decode_bytes(data).splitlines()[:40]
        lines.append("\nASCII STL Preview (first 40 lines):")
        lines.extend(preview_lines)
    return "\n".join(lines), meta


def _parse_obj(data: bytes, filename: str) -> tuple[str, dict[str, Any]]:
    text = _decode_bytes(data)
    v_count = vn_count = vt_count = f_count = 0
    objects: list[str] = []
    min_x = min_y = min_z = float("inf")
    max_x = max_y = max_z = float("-inf")
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("v "):
            v_count += 1
            parts = s.split()
            if len(parts) >= 4:
                try:
                    x, y, z = float(parts[1]), float(parts[2]), float(parts[3])
                    min_x, max_x = min(min_x, x), max(max_x, x)
                    min_y, max_y = min(min_y, y), max(max_y, y)
                    min_z, max_z = min(min_z, z), max(max_z, z)
                except ValueError:
                    pass
        elif s.startswith("vn "): vn_count += 1
        elif s.startswith("vt "): vt_count += 1
        elif s.startswith("f "): f_count += 1
        elif s.startswith(("o ", "g ")):
            objects.append(s[2:].strip())
    lines = [
        f"[OBJ 3D Model: {filename}]",
        f"File size: {len(data):,} bytes | Vertices: {v_count:,} | Normals: {vn_count:,} | UVs: {vt_count:,} | Faces: {f_count:,}",
    ]
    if v_count > 0 and math.isfinite(min_x):
        lines.append(f"Dimensions: X={max_x-min_x:.2f}, Y={max_y-min_y:.2f}, Z={max_z-min_z:.2f}")
    if objects:
        lines.append(f"Objects/Groups: {', '.join(objects[:20])}")
    lines.append("\nPreview (first 60 lines):")
    lines.extend(text.splitlines()[:60])
    return "\n".join(lines), {"kind": "obj", "vertices": v_count, "faces": f_count}


def _parse_3mf(data: bytes, filename: str) -> tuple[str, dict[str, Any]]:
    lines = [f"[3MF 3D Package: {filename}]", f"File size: {len(data):,} bytes"]
    objs = 0
    verts = 0
    tris = 0
    try:
        with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
            names = zf.namelist()
            lines.append(f"Archive entries: {', '.join(names[:20])}")
            for name in names:
                if name.endswith(".model"):
                    raw_xml = zf.read(name)
                    root = ET.fromstring(raw_xml)
                    unit = root.attrib.get("unit", "millimeter")
                    for elem in root.iter():
                        tag = elem.tag.split("}")[-1]
                        if tag == "object":
                            objs += 1
                        elif tag == "vertex":
                            verts += 1
                        elif tag == "triangle":
                            tris += 1
                    lines.append(f"Model '{name}': unit={unit}, objects={objs}, vertices={verts:,}, triangles={tris:,}")
    except Exception as exc:
        lines.append(f"3MF parse warning: {exc}")
    return "\n".join(lines), {"kind": "3mf", "objects": objs, "vertices": verts, "triangles": tris}


def _parse_gcode(data: bytes, filename: str) -> tuple[str, dict[str, Any]]:
    text = _decode_bytes(data)
    all_lines = text.splitlines()
    comments = [ln for ln in all_lines[:150] + all_lines[-80:] if ln.strip().startswith(";")]
    layers = sum(1 for ln in all_lines if ";LAYER:" in ln or "; layer " in ln.lower())
    lines = [
        f"[G-code Print File: {filename}]",
        f"Lines: {len(all_lines):,} | Detected layer markers: {layers:,}",
        "\nSlicer Metadata / Comments:",
        *comments[:50],
    ]
    return "\n".join(lines), {"kind": "gcode", "lines": len(all_lines), "layers": layers}


def _unescape_pdf_str(raw: bytes) -> str:
    out = bytearray()
    i, n = 0, len(raw)
    escapes = {
        ord("n"): 10, ord("r"): 13, ord("t"): 9, ord("b"): 8,
        ord("f"): 12, ord("("): 40, ord(")"): 41, ord("\\"): 92,
    }
    while i < n:
        c = raw[i]
        if c == 92 and i + 1 < n:
            nxt = raw[i + 1]
            if nxt in escapes:
                out.append(escapes[nxt]); i += 2
            elif nxt in (10, 13):
                i += 2
                if nxt == 13 and i < n and raw[i] == 10:
                    i += 1
            elif 48 <= nxt <= 55:
                od = []
                j = i + 1
                while j < n and len(od) < 3 and 48 <= raw[j] <= 55:
                    od.append(chr(raw[j])); j += 1
                out.append(int("".join(od), 8) & 0xFF); i = j
            else:
                out.append(nxt); i += 2
        else:
            out.append(c); i += 1
    try:
        return out.decode("utf-8")
    except UnicodeDecodeError:
        return out.decode("cp1252", errors="replace")


def _extract_pdf_parens(s: bytes) -> list[str]:
    res: list[str] = []
    i, n = 0, len(s)
    while i < n:
        if s[i] == 40:
            depth, j, buf = 1, i + 1, bytearray()
            while j < n and depth > 0:
                b = s[j]
                if b == 92 and j + 1 < n:
                    buf.append(b); buf.append(s[j + 1]); j += 2; continue
                if b == 40:
                    depth += 1
                elif b == 41:
                    depth -= 1
                    if depth == 0:
                        j += 1; break
                buf.append(b); j += 1
            res.append(_unescape_pdf_str(bytes(buf)))
            i = j
        else:
            i += 1
    return res


def _decode_pdf_stream(raw: bytes) -> bytes | None:
    import base64 as _b64
    import zlib as _zlib

    s = raw.strip()
    candidates: list[bytes] = [s]
    if b"~>" in s:
        try:
            candidates.insert(0, _b64.a85decode(s, adobe=True))
        except Exception:
            pass
    if s.endswith(b">") and len(s) > 2:
        try:
            candidates.append(bytes.fromhex(re.sub(rb"\s+", b"", s[:-1]).decode("ascii")))
        except Exception:
            pass
    for cand in candidates:
        for wbits in (_zlib.MAX_WBITS, -_zlib.MAX_WBITS):
            try:
                return _zlib.decompress(cand, wbits)
            except Exception:
                pass
        if b"BT" in cand and (b"Tj" in cand or b"TJ" in cand):
            return cand
    return None


def _extract_pdf_stdlib(data: bytes) -> tuple[str, int]:
    """Zero-dependency pure-stdlib PDF text extractor (ASCII85 + ASCIIHex + FlateDecode)."""
    page_count = len(re.findall(rb"/Type\s*/Page(?!s)\b", data))
    pages: list[str] = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\n?endstream", data, re.S):
        dec = _decode_pdf_stream(m.group(1))
        if not dec:
            continue
        lines: list[str] = []
        for bt in re.finditer(rb"BT(.*?)ET", dec, re.S):
            parts = _extract_pdf_parens(bt.group(1))
            if parts:
                txt = " ".join(p.strip() for p in parts if p.strip())
                if txt:
                    lines.append(txt)
        if lines:
            pages.append("\n".join(lines))
    body = "\n\n".join(f"--- Page {i} ---\n{p}" for i, p in enumerate(pages, 1))
    return body, max(page_count, len(pages))


def _parse_pdf(data: bytes, filename: str) -> tuple[str, dict[str, Any]]:
    # Tier 1: pypdf
    try:
        from pypdf import PdfReader  # type: ignore

        reader = PdfReader(io.BytesIO(data))
        pages_text: list[str] = []
        for idx, page in enumerate(reader.pages[:80], 1):
            txt = (page.extract_text() or "").strip()
            if txt:
                pages_text.append(f"--- Page {idx} ---\n{txt}")
        if pages_text:
            body = "\n\n".join(pages_text)
            header = f"[PDF Document: {filename}]\nPages: {len(reader.pages)} | File size: {len(data):,} bytes | Extractor: pypdf\n\n"
            return header + body, {"kind": "pdf", "pages": len(reader.pages), "extractor": "pypdf"}
    except Exception:
        pass

    # Tier 2: PyMuPDF (fitz)
    try:
        import fitz  # type: ignore

        doc = fitz.open(stream=data, filetype="pdf")
        pages_text = []
        for idx, page in enumerate(doc, 1):
            if idx > 80:
                break
            txt = (page.get_text("text") or "").strip()
            if txt:
                pages_text.append(f"--- Page {idx} ---\n{txt}")
        if pages_text:
            body = "\n\n".join(pages_text)
            header = f"[PDF Document: {filename}]\nPages: {len(doc)} | File size: {len(data):,} bytes | Extractor: pymupdf\n\n"
            return header + body, {"kind": "pdf", "pages": len(doc), "extractor": "pymupdf"}
    except Exception:
        pass

    # Tier 3: poppler pdftotext CLI
    try:
        import shutil as _shutil
        import subprocess as _sp

        if _shutil.which("pdftotext"):
            proc = _sp.run(
                ["pdftotext", "-layout", "-", "-"],
                input=data,
                capture_output=True,
                timeout=15,
            )
            txt = proc.stdout.decode("utf-8", errors="replace").strip() if proc.returncode == 0 else ""
            if txt:
                pc = len(re.findall(rb"/Type\s*/Page(?!s)\b", data)) or 1
                header = f"[PDF Document: {filename}]\nPages: ~{pc} | File size: {len(data):,} bytes | Extractor: pdftotext\n\n"
                return header + txt, {"kind": "pdf", "pages": pc, "extractor": "pdftotext"}
    except Exception:
        pass

    # Tier 4: Zero-dependency pure-stdlib stream decoder (ASCII85 + ASCIIHex + FlateDecode)
    try:
        body, pc = _extract_pdf_stdlib(data)
        if body.strip():
            header = f"[PDF Document: {filename}]\nPages: {pc} | File size: {len(data):,} bytes | Extractor: stdlib\n\n"
            return header + body, {"kind": "pdf", "pages": pc, "extractor": "stdlib"}
    except Exception:
        pass

    # Tier 5: Honest notice when no extractable text layer exists (e.g., scanned image PDF)
    pc = len(re.findall(rb"/Type\s*/Page(?!s)\b", data))
    return (
        f"[PDF Document: {filename}]\nPages: {pc or 'unknown'} | File size: {len(data):,} bytes\n"
        f"(No extractable text layer found — this PDF may be scanned/image-only. Install pypdf or poppler-utils for best results.)",
        {"kind": "pdf", "pages": pc, "fallback": True, "extractor": "none"},
    )


def _parse_docx(data: bytes, filename: str) -> tuple[str, dict[str, Any]]:
    with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
        xml_bytes = zf.read("word/document.xml")
    root = ET.fromstring(xml_bytes)
    paragraphs: list[str] = []
    for p in root.iter():
        if p.tag.endswith("}p"):
            texts = [t.text for t in p.iter() if t.tag.endswith("}t") and t.text]
            line = "".join(texts).strip()
            if line:
                paragraphs.append(line)
    return f"[Word Document: {filename}]\nParagraphs: {len(paragraphs)}\n\n" + "\n".join(paragraphs), {
        "kind": "docx",
        "paragraphs": len(paragraphs),
    }


def _parse_pptx(data: bytes, filename: str) -> tuple[str, dict[str, Any]]:
    out: list[str] = []
    with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
        slides = sorted(n for n in zf.namelist() if n.startswith("ppt/slides/slide") and n.endswith(".xml"))
        for idx, sname in enumerate(slides, 1):
            root = ET.fromstring(zf.read(sname))
            texts = [t.text.strip() for t in root.iter() if t.tag.endswith("}t") and t.text and t.text.strip()]
            if texts:
                out.append(f"--- Slide {idx} ---\n" + " ".join(texts))
    return f"[PowerPoint Deck: {filename}]\nSlides: {len(slides)}\n\n" + "\n\n".join(out), {
        "kind": "pptx",
        "slides": len(slides),
    }


def _parse_xlsx(data: bytes, filename: str) -> tuple[str, dict[str, Any]]:
    lines = [f"[Excel Workbook: {filename}]"]
    with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            sroot = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in sroot.iter():
                if si.tag.endswith("}si"):
                    shared.append("".join(t.text or "" for t in si.iter() if t.tag.endswith("}t")))
        sheets = sorted(n for n in zf.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"))
        lines.append(f"Sheets: {len(sheets)}")
        for sname in sheets[:10]:
            lines.append(f"\n--- {Path(sname).stem} ---")
            root = ET.fromstring(zf.read(sname))
            row_count = 0
            for row in root.iter():
                if not row.tag.endswith("}row"):
                    continue
                row_count += 1
                if row_count > 60:
                    continue
                vals: list[str] = []
                for c in row:
                    if not c.tag.endswith("}c"):
                        continue
                    ctype = c.attrib.get("t", "")
                    v_el = next((ch for ch in c if ch.tag.endswith("}v")), None)
                    if v_el is None or v_el.text is None:
                        is_el = next((ch for ch in c if ch.tag.endswith("}is")), None)
                        vals.append("".join(t.text or "" for t in is_el.iter() if t.tag.endswith("}t")) if is_el is not None else "")
                    elif ctype == "s":
                        try:
                            vals.append(shared[int(v_el.text)])
                        except Exception:
                            vals.append(v_el.text)
                    else:
                        vals.append(v_el.text)
                if any(vals):
                    lines.append(" | ".join(vals))
            if row_count > 60:
                lines.append(f"... ({row_count} total rows)")
    return "\n".join(lines), {"kind": "xlsx", "sheets": len(sheets)}


def _parse_odt(data: bytes, filename: str) -> tuple[str, dict[str, Any]]:
    with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
        root = ET.fromstring(zf.read("content.xml"))
    paras = ["".join(el.itertext()).strip() for el in root.iter() if el.tag.endswith("}p")]
    paras = [p for p in paras if p]
    return f"[ODT Document: {filename}]\n\n" + "\n".join(paras), {"kind": "odt", "paragraphs": len(paras)}


def _parse_ipynb(data: bytes, filename: str) -> tuple[str, dict[str, Any]]:
    nb = json.loads(_decode_bytes(data))
    cells = nb.get("cells", [])
    out = [f"[Jupyter Notebook: {filename}] | Cells: {len(cells)}"]
    for i, cell in enumerate(cells, 1):
        ctype = cell.get("cell_type", "cell")
        src = "".join(cell.get("source", [])) if isinstance(cell.get("source"), list) else str(cell.get("source", ""))
        out.append(f"\n--- Cell {i} ({ctype}) ---\n{src}")
    return "\n".join(out), {"kind": "ipynb", "cells": len(cells)}


def _parse_archive(data: bytes, filename: str) -> tuple[str, dict[str, Any]]:
    lines = [f"[Archive: {filename}]", f"File size: {len(data):,} bytes"]
    entries: list[str] = []
    previews: list[str] = []
    if filename.lower().endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
            infos = zf.infolist()
            lines.append(f"Total entries: {len(infos)}")
            for info in infos[:100]:
                entries.append(f"  {info.filename} ({info.file_size:,} B)")
                ext = Path(info.filename).suffix.lower()
                if (
                    len(previews) < 5
                    and not info.is_dir()
                    and 0 < info.file_size <= 8192
                    and (ext in CODE_EXTENSIONS or ext in TEXT_EXTENSIONS or ext in {".json", ".yaml", ".yml", ".toml"})
                ):
                    try:
                        previews.append(f"--- {info.filename} ---\n{_decode_bytes(zf.read(info))[:1200]}")
                    except Exception:
                        pass
    else:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as tf:
            members = tf.getmembers()
            lines.append(f"Total entries: {len(members)}")
            for m in members[:100]:
                entries.append(f"  {m.name} ({m.size:,} B)")
    lines.append("\nContents:")
    lines.extend(entries)
    if previews:
        lines.append("\nSmall Text File Previews:")
        lines.extend(previews)
    return "\n".join(lines), {"kind": "archive", "entries": len(entries)}


def _magic_hint(data: bytes) -> str:
    if data.startswith(b"%PDF"): return "PDF document"
    if data.startswith(b"PK\x03\x04"): return "ZIP/Office/3MF package"
    if data.startswith(b"\x1f\x8b"): return "gzip compressed stream"
    if data.startswith(b"\x89PNG"): return "PNG image"
    if data.startswith(b"\xff\xd8\xff"): return "JPEG image"
    if data.startswith(b"GIF8"): return "GIF image"
    if data.startswith(b"RIFF") and b"WAVE" in data[:16]: return "WAV audio"
    if data.startswith(b"ID3") or data.startswith(b"\xff\xfb"): return "MP3 audio"
    if data.startswith(b"SQLite format 3"): return "SQLite database"
    if data.startswith(b"\x7fELF"): return "ELF executable/library"
    if data.startswith(b"MZ"): return "Windows PE executable/DLL"
    return "unknown binary"


def _parse_binary_fallback(data: bytes, filename: str) -> tuple[str, dict[str, Any]]:
    sha = hashlib.sha256(data).hexdigest()[:16]
    hint = _magic_hint(data)
    hex_head = " ".join(f"{b:02x}" for b in data[:64])
    strings = re.findall(rb"[ -~]{6,}", data[:131_072])
    sample_strings = [s.decode("ascii", errors="ignore") for s in strings[:30]]
    lines = [
        f"[Binary File Inspection: {filename}]",
        f"Size: {len(data):,} bytes | Detected type: {hint} | SHA-256 prefix: {sha}",
        f"Header hex (first 64 B): {hex_head}",
    ]
    if sample_strings:
        lines.append("\nExtracted Printable Strings (sample):")
        lines.extend(sample_strings)
    return "\n".join(lines), {"kind": "binary", "detected_type": hint, "sha256_prefix": sha}


def parse_uploaded_file(filename: str, data: bytes, content_type: str = "") -> dict[str, Any]:
    """Parse any uploaded file and return normalized text + structured metadata."""
    safe_name = Path(filename or "attachment").name
    ext = Path(safe_name).suffix.lower()
    meta: dict[str, Any] = {"filename": safe_name, "extension": ext, "size_bytes": len(data), "content_type": content_type}

    try:
        if ext in STL_EXTENSIONS:
            text, extra = parse_stl_bytes(data, safe_name)
        elif ext == ".obj":
            text, extra = _parse_obj(data, safe_name)
        elif ext == ".3mf":
            text, extra = _parse_3mf(data, safe_name)
        elif ext == ".gcode":
            text, extra = _parse_gcode(data, safe_name)
        elif ext == ".pdf":
            text, extra = _parse_pdf(data, safe_name)
        elif ext == ".docx":
            text, extra = _parse_docx(data, safe_name)
        elif ext == ".pptx":
            text, extra = _parse_pptx(data, safe_name)
        elif ext == ".xlsx":
            text, extra = _parse_xlsx(data, safe_name)
        elif ext == ".odt":
            text, extra = _parse_odt(data, safe_name)
        elif ext == ".ipynb":
            text, extra = _parse_ipynb(data, safe_name)
        elif ext in ARCHIVE_EXTENSIONS:
            text, extra = _parse_archive(data, safe_name)
        else:
            # Check if file is mostly text (covers all code, CSV, JSON, SCAD, XML, YAML, STEP, unknown text!)
            sample = data[:4096]
            is_text = (b"\x00" not in sample) or ext in (CODE_EXTENSIONS | TEXT_EXTENSIONS | DATA_EXTENSIONS | {".scad", ".step", ".stp", ".ply", ".svg", ".rtf"})
            if is_text:
                text = _decode_bytes(data)
                extra = {"kind": "text", "lines": text.count("\n") + 1}
            else:
                text, extra = _parse_binary_fallback(data, safe_name)
    except Exception as exc:
        # Never hard-fail an import: degrade gracefully to text or binary inspection
        if b"\x00" not in data[:2048]:
            text = _decode_bytes(data)
            extra = {"kind": "text_fallback", "parse_warning": str(exc)}
        else:
            text, extra = _parse_binary_fallback(data, safe_name)
            extra["parse_warning"] = str(exc)

    text, truncated = _truncate(text)
    meta.update(extra)
    meta["truncated"] = truncated
    return {
        "ok": True,
        "name": safe_name,
        "content": text,
        "meta": meta,
    }
