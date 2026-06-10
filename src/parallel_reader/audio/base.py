"""Audio interfaces (SPEC §4 Stage 5) — Phase 4 is HOST/GPU-ONLY.

Defined now (hard-boundary instruction) so the host agent implements against a
contract with tests already written: tests/audio/test_audio_contracts.py.

Real implementations (host):
- WhisperXAligner: word-level forced alignment of the EN m4b (large-v3, CUDA)
- StyleBertVits2Engine / GptSovitsEngine: per-paragraph JP TTS (timestamps free)
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List, Protocol


@dataclass
class WordSpan:
    word: str
    start_ms: int
    end_ms: int


@dataclass
class ParagraphAlignment:
    paragraph_index: int       # index into the paragraph list given
    start_ms: int
    end_ms: int
    words: List[WordSpan]      # may be empty for coarse aligners


class AudioAligner(Protocol):
    """Force-align a known text against an audiobook file."""
    name: str

    def align(self, audio_path: Path, paragraphs: List[str],
              lang: str) -> List[ParagraphAlignment]:
        """Return one ParagraphAlignment per input paragraph, in order,
        monotonically non-overlapping, covering [0, duration]."""
        ...


class TTSEngine(Protocol):
    """Per-paragraph TTS generation (SPEC decision #8: timestamps for free)."""
    name: str

    def synthesize(self, text: str, lang: str, voice: str,
                   out_path: Path) -> Path:
        """Write a wav file for one paragraph; return the path written."""
        ...
