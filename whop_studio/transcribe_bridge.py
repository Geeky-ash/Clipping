"""Transcription bridge for whop_studio using PeakCut's local sherpa-onnx ASR or faster-whisper."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

from .subtitles import WordToken

PEAKCUT_DIR = Path(__file__).resolve().parent.parent / "peakcut"


def extract_pcm16k(video_path: str | Path, start: float | None = None, end: float | None = None) -> np.ndarray:
    """Extract mono 16kHz signed 16-bit PCM audio from a video slice using ffmpeg."""
    cmd = ["ffmpeg", "-v", "error"]
    if start is not None and start > 0:
        cmd += ["-ss", f"{start:.3f}"]
    cmd += ["-i", str(video_path)]
    if end is not None and end > 0:
        dur = end - (start or 0.0)
        if dur > 0:
            cmd += ["-t", f"{dur:.3f}"]
    cmd += ["-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"]
    proc = subprocess.run(cmd, capture_output=True, check=True)
    return np.frombuffer(proc.stdout, dtype=np.int16)


def transcribe_slice(
    video_path: str | Path,
    start: float | None = None,
    end: float | None = None,
    lang: str = "en",
) -> list[WordToken]:
    """Transcribe a video (or time slice) into word-level tokens relative to clip start."""
    # Prefer faster-whisper if available in the active interpreter (CUDA GPU fast path)
    try:
        from faster_whisper import WhisperModel  # type: ignore

        tmp_wav = Path(video_path).with_suffix(".tmp_asr.wav")
        cmd = ["ffmpeg", "-y", "-v", "error"]
        if start is not None and start > 0:
            cmd += ["-ss", f"{start:.3f}"]
        cmd += ["-i", str(video_path)]
        if end is not None and end > 0:
            dur = end - (start or 0.0)
            if dur > 0:
                cmd += ["-t", f"{dur:.3f}"]
        cmd += ["-vn", "-ac", "1", "-ar", "16000", str(tmp_wav)]
        subprocess.run(cmd, check=True)
        try:
            device = "cuda"
            compute = "float16"
            try:
                model = WhisperModel("small", device=device, compute_type=compute)
            except Exception:
                model = WhisperModel("small", device="cpu", compute_type="int8")
            segments, _ = model.transcribe(str(tmp_wav), language=lang, word_timestamps=True)
            tokens: list[WordToken] = []
            for seg in segments:
                for w in getattr(seg, "words", []) or []:
                    tokens.append(WordToken(word=w.word.strip(), start=float(w.start), end=float(w.end)))
            return tokens
        finally:
            tmp_wav.unlink(missing_ok=True)
    except ImportError:
        pass

    # Fallback: PeakCut's local sherpa-onnx Parakeet model (zero GPU needed, fast on CPU)
    if str(PEAKCUT_DIR) not in sys.path:
        sys.path.insert(0, str(PEAKCUT_DIR))
    import os
    os.environ.setdefault("PEAKCUT_DATA", str(PEAKCUT_DIR / "data"))
    from studio import fetch_model, transcribe as pc_transcribe  # type: ignore

    if not fetch_model.ready(lang):
        fetch_model.ensure(lang)
    pcm = extract_pcm16k(video_path, start=start, end=end)
    raw_words = pc_transcribe.transcribe(pcm, lang=lang)
    return [WordToken(word=w["w"], start=float(w["s"]), end=float(w["e"])) for w in raw_words]


def load_words_json(path: str | Path) -> list[WordToken]:
    """Load word timestamps from JSON ([{'w','s','e'}] or [{'word','start','end'}])."""
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    tokens: list[WordToken] = []
    for item in data:
        w = item.get("w") or item.get("word") or ""
        s = item.get("s") if "s" in item else item.get("start", 0.0)
        e = item.get("e") if "e" in item else item.get("end", s + 0.2)
        if str(w).strip():
            tokens.append(WordToken(word=str(w).strip(), start=float(s), end=float(e)))
    return tokens
