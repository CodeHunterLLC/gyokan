"""Audiobook transcode helpers (SPEC §4 Stage 5) — real, tested (ffmpeg in PATH)."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

STREAMABLE_CODECS = {"aac", "opus", "mp3"}


def probe(path: "Path | str") -> dict:
    """ffprobe: {duration_ms, codec}."""
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
         "stream=codec_name:format=duration", "-of", "json", str(path)],
        capture_output=True, text=True, check=True)
    data = json.loads(res.stdout)
    dur = float(data.get("format", {}).get("duration", 0.0))
    codec = (data.get("streams") or [{}])[0].get("codec_name", "")
    return {"duration_ms": int(dur * 1000), "codec": codec}


def transcode_audiobook(src: "Path | str", dst: "Path | str",
                        bitrate: str = "64k") -> dict:
    """Transcode to streamable AAC (.m4a); stream-copy when already AAC.
    Returns probe() of the output."""
    src, dst = Path(src), Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    codec = probe(src)["codec"]
    audio_args = (["-c:a", "copy"] if codec == "aac" and dst.suffix == ".m4a"
                  else ["-c:a", "aac", "-b:a", bitrate])
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vn", *audio_args,
         str(dst)], check=True, capture_output=True)
    return probe(dst)


def wav_duration_ms(path: "Path | str") -> int:
    import wave
    with wave.open(str(path), "rb") as w:
        return int(w.getnframes() * 1000 / w.getframerate())
