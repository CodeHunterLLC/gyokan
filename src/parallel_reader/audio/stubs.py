"""STUB audio implementations — obviously-fake data, sandbox-safe.

HANDOFF: real impls must pass tests/audio/test_audio_contracts.py (the suite
is parameterized; add the real classes to IMPLEMENTATIONS there).
"""
from __future__ import annotations

import math
import struct
import wave
from pathlib import Path
from typing import List

from .base import ParagraphAlignment, WordSpan

FAKE_MS_PER_CHAR = 60       # obviously fake: fixed reading speed
STUB_SILENCE_S = 1.0


class StubAligner:
    """Evenly spreads paragraphs over a fake duration proportional to text
    length. Word spans split the paragraph span uniformly."""
    name = "stub-aligner"

    def align(self, audio_path: Path, paragraphs: List[str],
              lang: str) -> List[ParagraphAlignment]:
        out: List[ParagraphAlignment] = []
        cursor = 0
        for i, text in enumerate(paragraphs):
            dur = max(200, len(text) * FAKE_MS_PER_CHAR)
            words = text.split() or [text]
            step = dur // max(len(words), 1)
            spans = [WordSpan(w, cursor + j * step,
                              cursor + (j + 1) * step if j < len(words) - 1
                              else cursor + dur)
                     for j, w in enumerate(words)]
            out.append(ParagraphAlignment(i, cursor, cursor + dur, spans))
            cursor += dur
        return out


class StubTTSEngine:
    """Writes 1 second of silence (16 kHz mono 16-bit wav) regardless of text."""
    name = "stub-tts"

    def synthesize(self, text: str, lang: str, voice: str,
                   out_path: Path) -> Path:
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        rate = 16000
        n = int(rate * STUB_SILENCE_S)
        with wave.open(str(out_path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(struct.pack(f"<{n}h", *([0] * n)))
        return out_path
