"""JP-capable TTS engines — SKELETONS (SPEC §4 Stage 5, decision #8).

The owner has an existing PyTorch XTTS-based audiobook tool; SPEC says upgrade
its backend to Style-Bert-VITS2 or GPT-SoVITS (XTTS v2 Japanese is weak).
Per-paragraph generation means timestamps are free — stage5 handles all of
that; these classes only turn (text, lang, voice) into one wav.

COPILOT TODO (per engine):
- StyleBertVits2Engine:
    1. pip install style-bert-vits2 (or clone litagin02/Style-Bert-VITS2)
    2. Load a JP model once in __init__ (e.g. jvnv-F1-jp / koharune-ami or a
       custom-trained voice); keep on GPU between calls.
    3. synthesize(): model.infer(text) -> (sr, ndarray); write 16-bit PCM wav
       to out_path (soundfile.write or wave module). Respect `voice` as the
       model/style name; document available styles in HANDOFF.
- GptSovitsEngine:
    1. Set up GPT-SoVITS (RVC-Boss/GPT-SoVITS); it supports few-shot voice
       cloning from a short reference clip — pass reference via `voice`
       (path to ref wav + transcript), cache per-voice sessions.
    2. synthesize(): TTS pipeline -> wav at out_path.
- Both must pass tests/audio/test_audio_contracts.py unchanged (append to
  TTS_ENGINES). Long-paragraph chunking (>~200 chars) belongs INSIDE the
  engine; concatenate audio before writing.
"""
from __future__ import annotations

from pathlib import Path


class StyleBertVits2Engine:
    name = "style-bert-vits2"

    def __init__(self, model_dir: "Path | str | None" = None,
                 device: str = "cuda"):
        self.model_dir = model_dir
        self.device = device
        # COPILOT TODO: load model here (once), not per-call.

    def synthesize(self, text: str, lang: str, voice: str,
                   out_path: Path) -> Path:
        raise NotImplementedError(
            "host implementation required — see module docstring / HANDOFF.md")


class GptSovitsEngine:
    name = "gpt-sovits"

    def __init__(self, repo_dir: "Path | str | None" = None,
                 device: str = "cuda"):
        self.repo_dir = repo_dir
        self.device = device
        # COPILOT TODO: init pipelines here; support voice cloning via ref clip.

    def synthesize(self, text: str, lang: str, voice: str,
                   out_path: Path) -> Path:
        raise NotImplementedError(
            "host implementation required — see module docstring / HANDOFF.md")
