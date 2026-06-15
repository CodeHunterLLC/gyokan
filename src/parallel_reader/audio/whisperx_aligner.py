"""WhisperX forced aligner — SKELETON. The rollup half is real and tested
(audio/rollup.py); only `_transcribe_words` needs the host GPU.

COPILOT TODO (the only seam) — API verified against m-bain/whisperX docs
2026-06-10:
    1. pip install whisperx (CUDA torch already on host)
    2. In _transcribe_words():
         import whisperx
         model = whisperx.load_model(self.model_name, self.device,
                                     compute_type="float16")
         audio = whisperx.load_audio(str(audio_path))
         result = model.transcribe(audio, language=lang, batch_size=16)
         align_model, meta = whisperx.load_align_model(
             language_code=result["language"], device=self.device)
         aligned = whisperx.align(result["segments"], align_model, meta,
                                  audio, self.device,
                                  return_char_alignments=False)
         return [WordSpan(w["word"], int(w["start"]*1000), int(w["end"]*1000))
                 for seg in aligned["segments"] for w in seg.get("words", [])
                 if "start" in w and "end" in w]
       (words occasionally lack start/end — the guard above is required)
    3. Append WhisperXAligner() to ALIGNERS in
       tests/audio/test_audio_contracts.py and run pytest.
    4. Memory note: 5090/32GB is plenty for large-v3; free the align model
       between books if batching.
"""
from __future__ import annotations

from pathlib import Path
from typing import List

from .base import ParagraphAlignment, WordSpan
from .rollup import rollup_words_to_paragraphs


class WhisperXAligner:
    name = "whisperx:large-v3"

    def __init__(self, device: str = "cuda", model_name: str = "large-v3",
                 compute_type: str = "float16", batch_size: int = 16):
        self.device = device
        self.model_name = model_name
        self.compute_type = compute_type
        self.batch_size = batch_size

    def _transcribe_words(self, audio_path: Path, lang: str) -> List[WordSpan]:
        import whisperx

        model = whisperx.load_model(self.model_name, self.device,
                                    compute_type=self.compute_type)
        audio = whisperx.load_audio(str(audio_path))
        result = model.transcribe(audio, language=lang, batch_size=self.batch_size)
        align_model, meta = whisperx.load_align_model(
            language_code=result["language"], device=self.device)
        aligned = whisperx.align(result["segments"], align_model, meta,
                                 audio, self.device,
                                 return_char_alignments=False)
        return [WordSpan(w["word"], int(w["start"] * 1000), int(w["end"] * 1000))
                for seg in aligned["segments"] for w in seg.get("words", [])
                if "start" in w and "end" in w]

    def align(self, audio_path: Path, paragraphs: List[str],
              lang: str) -> List[ParagraphAlignment]:
        words = self._transcribe_words(audio_path, lang)
        return rollup_words_to_paragraphs(words, paragraphs)
