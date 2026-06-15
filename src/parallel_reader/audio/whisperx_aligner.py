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

HOST NOTES (implemented 2026-06-15, RTX 5090 / torch 2.8.0+cu128):
    - This aligns the ENGLISH audiobook; rollup.normalize_words is ASCII-only
      by design (JP audio gets per-paragraph timestamps free from TTS).
    - ASR (CTranslate2 whisper) runs on CPU by default: GPU CT2 transcription
      returns silently-empty results once torch's cuDNN is resident on this
      Blackwell stack. The wav2vec2 forced-alignment stays on the GPU. Pass
      asr_device="cuda" to opt back in (a CPU safety-net retry still guards it).
    - On Windows without Developer Mode set HF_HUB_DISABLE_SYMLINKS=1 so the
      whisper/align model downloads don't trip os.symlink (WinError 1314).
"""
from __future__ import annotations

from pathlib import Path
from typing import List

from .base import ParagraphAlignment, WordSpan
from .rollup import rollup_words_to_paragraphs


class WhisperXAligner:
    name = "whisperx:large-v3"

    def __init__(self, device: str = "cuda", model_name: str = "large-v3",
                 compute_type: str = "float16", batch_size: int = 16,
                 asr_device: str = "cpu", asr_compute_type: str = "int8"):
        # `device` drives the wav2vec2 forced-alignment (GPU-worthy, fast).
        # `asr_device` drives the CTranslate2 whisper transcription. It defaults
        # to CPU because CT2 GPU transcription returns silently-empty results on
        # this Blackwell + torch-cu128 stack once PyTorch's cuDNN is resident
        # (verified flaky on RTX 5090 / sm_120). CPU int8 transcription is
        # deterministic; set asr_device="cuda" to opt back into GPU ASR.
        self.device = device
        self.model_name = model_name
        self.compute_type = compute_type
        self.batch_size = batch_size
        self.asr_device = asr_device
        self.asr_compute_type = asr_compute_type
        self._model = None              # faster-whisper pipeline (load once)
        self._gpu_model = None          # optional GPU ASR retry pipeline
        self._align_cache: dict = {}    # lang_code -> (align_model, metadata)

    def _get_model(self, lang: str):
        # Cache a single ASR pipeline and preset the language to avoid the lossy
        # auto-detect path (and the empty result a re-load can produce).
        if self._model is None:
            import whisperx
            self._model = whisperx.load_model(
                self.model_name, self.asr_device,
                compute_type=self.asr_compute_type, language=lang)
        return self._model

    def _get_align_model(self, lang_code: str):
        if lang_code not in self._align_cache:
            import whisperx
            self._align_cache[lang_code] = whisperx.load_align_model(
                language_code=lang_code, device=self.device)
        return self._align_cache[lang_code]

    @staticmethod
    def _empty_result(result) -> bool:
        segs = result.get("segments") or []
        return not segs or all(not s.get("text", "").strip() for s in segs)

    def _transcribe(self, audio, lang: str):
        result = self._get_model(lang).transcribe(
            audio, language=lang, batch_size=self.batch_size)
        if self.asr_device != "cpu" and self._empty_result(result):
            # Safety net: if GPU ASR was requested and came back empty, retry
            # once on CPU so a flaky CUDA transcription never drops the words.
            import whisperx
            if self._gpu_model is None:  # reuse slot to hold the CPU model
                self._gpu_model = whisperx.load_model(
                    self.model_name, "cpu", compute_type="int8", language=lang)
            result = self._gpu_model.transcribe(
                audio, language=lang, batch_size=self.batch_size)
        return result

    def _transcribe_words(self, audio_path: Path, lang: str) -> List[WordSpan]:
        import whisperx

        audio = whisperx.load_audio(str(audio_path))
        result = self._transcribe(audio, lang)
        align_model, meta = self._get_align_model(result["language"])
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
