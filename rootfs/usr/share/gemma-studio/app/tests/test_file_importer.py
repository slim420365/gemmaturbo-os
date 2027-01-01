"""Lightweight pytest suite for app/backend/file_importer.py."""
from __future__ import annotations

import io
import struct
import sys
import zipfile
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1] / "app"
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from backend import file_importer as fi  # noqa: E402


def _ascii_stl() -> bytes:
    return (
        b"solid test_tri\n"
        b"  facet normal 0 0 1\n    outer loop\n"
        b"      vertex 0 0 0\n      vertex 10 0 0\n      vertex 0 20 0\n"
        b"    endloop\n  endfacet\n"
        b"  facet normal 1 0 0\n    outer loop\n"
        b"      vertex 10 0 0\n      vertex 10 20 30\n      vertex 0 20 0\n"
        b"    endloop\n  endfacet\n"
        b"endsolid test_tri\n"
    )


def _binary_stl() -> bytes:
    header = b"PytestBinarySTL".ljust(80, b"\x00")
    tri = struct.pack("<12fH", 0, 0, 1, 0, 0, 0, 25, 0, 0, 0, 15, 5, 0)
    return header + struct.pack("<I", 1) + tri


def test_parse_ascii_stl():
    res = fi.parse_uploaded_file("cube.stl", _ascii_stl())
    assert res["ok"] is True
    assert res["meta"]["format"] == "ascii"
    assert res["meta"]["triangles"] == 2


def test_parse_binary_stl():
    res = fi.parse_uploaded_file("gear.stl", _binary_stl())
    assert res["ok"] is True
    assert res["meta"]["format"] == "binary"
    assert res["meta"]["triangles"] == 1


def test_parse_zip_preview():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("hello.py", "print('hello')")
    res = fi.parse_uploaded_file("bundle.zip", buf.getvalue())
    assert res["ok"] is True
    assert "hello.py" in res["content"]


def test_supported_summary_all_files_fallback():
    summary = fi.get_supported_summary()
    assert ".stl" in summary["all_extensions"]
    assert summary["all_files_fallback"] is True
