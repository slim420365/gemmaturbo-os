"""Google Speech Recognition backend + Native Linux PipeWire/ALSA mic recorder fallback.

Zero Whisper / zero PyAudio bloat:
- Browser/WebKitGTK uploads a 16 kHz PCM WAV to transcribe_wav_google().
- If WebKitGTK denies or lacks getUserMedia, start_native_recording() / stop_native_recording()
  captures 16 kHz mono WAV directly via Fedora's built-in pw-record / parecord / arecord!
"""
from __future__ import annotations

import io
import os
import shutil
import signal
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Any

_REC_LOCK = threading.Lock()
_REC_STATE: dict[str, Any] = {"proc": None, "path": None, "tool": None}


def transcribe_wav_google(wav_bytes: bytes, language: str = "en-US") -> dict[str, str]:
    """Transcribe a 16-bit PCM WAV buffer using Google's Speech Recognition API."""
    if not wav_bytes or len(wav_bytes) < 64:
        return {"text": "", "error": "Audio clip was too short. Hold or speak a bit longer."}

    import speech_recognition as sr  # Lazy import: 0 RAM overhead unless invoked

    recognizer = sr.Recognizer()
    try:
        with sr.AudioFile(io.BytesIO(wav_bytes)) as source:
            audio_data = recognizer.record(source)
        text = recognizer.recognize_google(audio_data, language=language)
        return {"text": text.strip(), "error": ""}
    except sr.UnknownValueError:
        return {"text": "", "error": "Google Voice didn't catch clear speech. Try again."}
    except sr.RequestError as exc:
        return {"text": "", "error": f"Could not reach Google Voice Recognition service: {exc}"}
    except Exception as exc:
        return {"text": "", "error": f"Audio decoding error: {exc}"}


def _pick_recorder_cmd(wav_path: Path) -> tuple[str, list[str]] | None:
    if shutil.which("pw-record"):
        return ("pw-record", ["pw-record", "--rate=16000", "--channels=1", "--format=s16", str(wav_path)])
    if shutil.which("parecord"):
        return ("parecord", ["parecord", "--rate=16000", "--channels=1", "--format=s16le", "--file-format=wav", str(wav_path)])
    if shutil.which("arecord"):
        return ("arecord", ["arecord", "-f", "S16_LE", "-r", "16000", "-c", "1", "-t", "wav", str(wav_path)])
    return None


def start_native_recording() -> dict[str, Any]:
    """Start native Fedora PipeWire/PulseAudio/ALSA microphone capture to a temp WAV."""
    with _REC_LOCK:
        # Clean up any stale process first
        prev = _REC_STATE.get("proc")
        if prev is not None and prev.poll() is None:
            try:
                prev.terminate()
                prev.wait(timeout=1.5)
            except Exception:
                try:
                    prev.kill()
                except Exception:
                    pass
        prev_path = _REC_STATE.get("path")
        if prev_path:
            try:
                Path(prev_path).unlink(missing_ok=True)
            except Exception:
                pass

        fd, tmp_name = tempfile.mkstemp(prefix="gemma_voice_", suffix=".wav")
        os.close(fd)
        wav_path = Path(tmp_name)
        chosen = _pick_recorder_cmd(wav_path)
        if not chosen:
            wav_path.unlink(missing_ok=True)
            return {"ok": False, "error": "No Linux audio recorder found (pw-record, parecord, or arecord)."}

        tool_name, cmd = chosen
        try:
            proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            _REC_STATE["proc"] = proc
            _REC_STATE["path"] = wav_path
            _REC_STATE["tool"] = tool_name
            return {"ok": True, "tool": tool_name}
        except Exception as exc:
            wav_path.unlink(missing_ok=True)
            return {"ok": False, "error": f"Could not start {tool_name}: {exc}"}


def stop_native_recording(language: str = "en-US") -> dict[str, Any]:
    """Stop active native recording, transcribe the captured WAV, and clean up temp audio."""
    with _REC_LOCK:
        proc = _REC_STATE.get("proc")
        wav_path: Path | None = _REC_STATE.get("path")
        _REC_STATE["proc"] = None
        _REC_STATE["path"] = None
        _REC_STATE["tool"] = None

    if proc is not None and proc.poll() is None:
        try:
            proc.send_signal(signal.SIGINT)
            proc.wait(timeout=2.0)
        except Exception:
            try:
                proc.terminate()
                proc.wait(timeout=1.0)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

    if not wav_path or not wav_path.is_file():
        return {"text": "", "error": "No native audio recording was active."}

    try:
        wav_bytes = wav_path.read_bytes()
    finally:
        wav_path.unlink(missing_ok=True)

    return transcribe_wav_google(wav_bytes, language=language)
