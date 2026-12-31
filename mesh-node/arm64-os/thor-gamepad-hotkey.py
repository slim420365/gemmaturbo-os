#!/usr/bin/env python3
"""GemmaTurbo OS v3.0.0 — Lightweight Gamepad Chord Hotkey Daemon (<2 MB RAM, stdlib only).

Watches Linux /dev/input/event* devices for a 2.0-second simultaneous hold of:
  Select (BTN_SELECT=314) + L1 (BTN_TL=310) + R1 (BTN_TR=311)
and cleanly toggles Game Mode <-> AI Mode (or opens the Bottom Control Deck).
Respects controls.gamepad_hotkey_enabled in ~/.config/gemma-thor/config.json.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import os
import select
import struct
import subprocess
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
NODE_DIR = BASE.parent
SWITCHER = NODE_DIR / "gemma-node-mode-switch.sh"

_spec = importlib.util.spec_from_file_location("thor_config", str(BASE / "thor-config.py"))
thor_config = importlib.util.module_from_spec(_spec)  # type: ignore[arg-type]
_spec.loader.exec_module(thor_config)  # type: ignore[union-attr]

EV_KEY = 0x01
BTN_TL = 310      # L1
BTN_TR = 311      # R1
BTN_SELECT = 314  # Select / Back
CHORD_CODES = frozenset({BTN_SELECT, BTN_TL, BTN_TR})
HOLD_SECONDS = float(os.environ.get("THOR_HOTKEY_HOLD_SEC", "2.0"))
COOLDOWN_SECONDS = 4.0

# Linux struct input_event on 64-bit ARM64/x86_64: llHHi (24 bytes)
EVENT_FMT = "llHHi"
EVENT_SIZE = struct.calcsize(EVENT_FMT)


class ChordTracker:
    """Pure state machine for Select + L1 + R1 hold detection."""

    def __init__(self, hold_sec: float = HOLD_SECONDS, cooldown_sec: float = COOLDOWN_SECONDS):
        self.hold_sec = hold_sec
        self.cooldown_sec = cooldown_sec
        self.pressed: set[int] = set()
        self.chord_started_at: float | None = None
        self.last_fired_at: float = 0.0

    def feed_key(self, code: int, value: int, now: float) -> bool:
        """Feed an EV_KEY event (value: 0=up, 1=down, 2=repeat). Returns True if chord fires."""
        if code not in CHORD_CODES:
            return False
        if value == 1:
            self.pressed.add(code)
            if self.pressed == CHORD_CODES and self.chord_started_at is None:
                self.chord_started_at = now
        elif value == 0:
            self.pressed.discard(code)
            self.chord_started_at = None
        return self.check_hold(now)

    def check_hold(self, now: float) -> bool:
        if self.chord_started_at is not None and self.pressed == CHORD_CODES:
            if (now - self.chord_started_at) >= self.hold_sec and (now - self.last_fired_at) >= self.cooldown_sec:
                self.last_fired_at = now
                self.chord_started_at = None
                return True
        return False


def _trigger_toggle() -> None:
    cfg = thor_config.load_config()
    if not cfg.get("controls", {}).get("gamepad_hotkey_enabled", True):
        return
    subprocess.Popen(["sh", str(SWITCHER), "toggle"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _open_input_fds() -> dict[int, str]:
    fds: dict[int, str] = {}
    for dev in sorted(glob.glob("/dev/input/event*")):
        try:
            fd = os.open(dev, os.O_RDONLY | os.O_NONBLOCK)
            fds[fd] = dev
        except OSError:
            continue
    return fds


def run_daemon() -> int:
    tracker = ChordTracker()
    fds = _open_input_fds()
    last_scan = time.monotonic()
    print(f"[ThorHotkey] Watching {len(fds)} input devices for Select+L1+R1 ({HOLD_SECONDS:.1f}s hold)", flush=True)
    while True:
        now = time.monotonic()
        if (now - last_scan) > 15.0:
            for fd in list(fds.keys()):
                try:
                    os.close(fd)
                except OSError:
                    pass
            fds = _open_input_fds()
            last_scan = now
        if not fds:
            time.sleep(2.0)
            continue
        rlist, _, _ = select.select(list(fds.keys()), [], [], 0.25)
        now = time.monotonic()
        for fd in rlist:
            try:
                raw = os.read(fd, EVENT_SIZE * 16)
            except OSError:
                continue
            for off in range(0, len(raw) - (len(raw) % EVENT_SIZE), EVENT_SIZE):
                _sec, _usec, ev_type, code, value = struct.unpack_from(EVENT_FMT, raw, off)
                if ev_type == EV_KEY and tracker.feed_key(code, value, now):
                    _trigger_toggle()
        if tracker.check_hold(now):
            _trigger_toggle()


def _self_test() -> int:
    t = ChordTracker(hold_sec=2.0, cooldown_sec=4.0)
    assert not t.feed_key(BTN_SELECT, 1, 10.0)
    assert not t.feed_key(BTN_TL, 1, 10.1)
    assert not t.feed_key(BTN_TR, 1, 10.2)
    assert not t.check_hold(11.9)
    assert t.check_hold(12.3)
    # Cooldown prevents double fire
    assert not t.check_hold(12.5)
    print(json.dumps({"ok": True, "chord": "Select+L1+R1", "hold_sec": 2.0}))
    return 0


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        raise SystemExit(_self_test())
    raise SystemExit(run_daemon())
