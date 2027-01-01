#!/usr/bin/env python3
"""Minimal self-contained Android boot.img (header_version 0) writer for Qualcomm ABL."""
import argparse
import hashlib
import struct
from pathlib import Path


def pad_size(n: int, page_size: int) -> int:
    return (page_size - (n % page_size)) % page_size


def parse_os_version(ver_str: str) -> int:
    parts = [int(p) for p in ver_str.split(".")[:3]]
    while len(parts) < 3:
        parts.append(0)
    a, b, c = parts
    return ((a & 0x7F) << 14) | ((b & 0x7F) << 7) | (c & 0x7F)


def parse_patch_level(patch_str: str) -> int:
    y, m = [int(p) for p in patch_str.split("-")[:2]]
    return (((y - 2000) & 0x7F) << 4) | (m & 0x0F)


def main() -> int:
    ap = argparse.ArgumentParser(description="Build Android boot.img v0 for Qualcomm ABL")
    ap.add_argument("--kernel", required=True)
    ap.add_argument("--ramdisk", required=True)
    ap.add_argument("--base", type=lambda x: int(x, 0), default=0x10000000)
    ap.add_argument("--pagesize", type=int, default=2048)
    ap.add_argument("--kernel_offset", type=lambda x: int(x, 0), default=0x00008000)
    ap.add_argument("--ramdisk_offset", type=lambda x: int(x, 0), default=0x06000000)
    ap.add_argument("--second_offset", type=lambda x: int(x, 0), default=0x00F00000)
    ap.add_argument("--tags_offset", type=lambda x: int(x, 0), default=0x00000100)
    ap.add_argument("--header_version", type=int, default=0)
    ap.add_argument("--os_version", default="12.0.0")
    ap.add_argument("--os_patch_level", default="2027-01")
    ap.add_argument("--cmdline", default="")
    ap.add_argument("--board", default="")
    ap.add_argument("-o", "--output", required=True)
    args = ap.parse_args()

    kernel = Path(args.kernel).read_bytes()
    ramdisk = Path(args.ramdisk).read_bytes()
    page_size = args.pagesize

    cmdline_bytes = args.cmdline.encode("utf-8")
    if len(cmdline_bytes) > 512 + 1024:
        raise SystemExit("cmdline exceeds Android boot.img v0 limit")
    cmd_main = cmdline_bytes[:512].ljust(512, b"\x00")
    cmd_extra = cmdline_bytes[512:512 + 1024].ljust(1024, b"\x00")
    board_bytes = args.board.encode("utf-8")[:16].ljust(16, b"\x00")

    os_ver_packed = (parse_os_version(args.os_version) << 11) | parse_patch_level(args.os_patch_level)

    k_addr = args.base + args.kernel_offset
    r_addr = args.base + args.ramdisk_offset
    s_addr = args.base + args.second_offset
    t_addr = args.base + args.tags_offset

    sha = hashlib.sha1()
    for blob in (kernel, ramdisk):
        sha.update(blob)
        sha.update(struct.pack("<I", len(blob)))
    sha.update(struct.pack("<I", 0))  # second_size = 0
    id_bytes = sha.digest().ljust(32, b"\x00")
    id_words = struct.unpack("<8I", id_bytes)

    header = struct.pack(
        "<8s10I16s512s8I1024s",
        b"ANDROID!",
        len(kernel), k_addr,
        len(ramdisk), r_addr,
        0, s_addr,
        t_addr, page_size,
        args.header_version, os_ver_packed,
        board_bytes,
        cmd_main,
        *id_words,
        cmd_extra,
    )
    header += b"\x00" * pad_size(len(header), page_size)

    out = bytearray()
    out.extend(header)
    out.extend(kernel)
    out.extend(b"\x00" * pad_size(len(kernel), page_size))
    out.extend(ramdisk)
    out.extend(b"\x00" * pad_size(len(ramdisk), page_size))

    Path(args.output).write_bytes(bytes(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
