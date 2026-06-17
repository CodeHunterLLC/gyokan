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

import re
import wave
from pathlib import Path


def _write_wav_int16(out_path: Path, sample_rate: int, samples) -> Path:
    """Write a float32/float64 [-1,1] or int16 ndarray as a 16-bit PCM wav."""
    import numpy as np

    arr = np.asarray(samples)
    if arr.dtype.kind == "f":
        arr = np.clip(arr, -1.0, 1.0)
        arr = (arr * 32767.0).astype("<i2")
    else:
        arr = arr.astype("<i2")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sample_rate))
        w.writeframes(arr.tobytes())
    return out_path


def _chunk_text(text: str, limit: int = 200) -> "list[str]":
    """Split long paragraphs on JP/Latin sentence boundaries so the engine
    never sees a runaway input. Concatenation happens after synthesis."""
    text = text.strip()
    if len(text) <= limit:
        return [text] if text else []
    # Split keeping the terminator attached.
    parts = re.split(r"(?<=[。！？!?．\.])\s*", text)
    chunks, cur = [], ""
    for part in parts:
        if not part:
            continue
        if len(cur) + len(part) > limit and cur:
            chunks.append(cur)
            cur = part
        else:
            cur += part
    if cur:
        chunks.append(cur)
    return chunks or [text]


class StyleBertVits2Engine:
    name = "style-bert-vits2"

    def __init__(self, model_dir: "Path | str | None" = None,
                 device: str = "cuda",
                 bert_model: str = "ku-nlp/deberta-v2-large-japanese-char-wwm"):
        self.device = device
        self._model = None
        self._sr = None
        # Resolve the model assets directory (safetensors + config + style vec).
        if model_dir is None:
            import os
            model_dir = os.environ.get("SBV2_MODEL_DIR", "model_assets")
        self.model_dir = Path(model_dir)
        self.bert_model = bert_model
        self._load()

    def _load(self) -> None:
        from style_bert_vits2.constants import Languages
        from style_bert_vits2.nlp import bert_models
        from style_bert_vits2.tts_model import TTSModel

        # JP BERT for phrasing/accent — loaded once, cached on GPU.
        # transformers>=5 honours the checkpoint's saved torch_dtype (fp16),
        # which clashes with the fp32 synth net; force fp32 to keep conv inputs
        # and weights the same dtype.
        bert = bert_models.load_model(Languages.JP, self.bert_model)
        try:
            bert.float()
        except Exception:
            pass
        bert_models.load_tokenizer(Languages.JP, self.bert_model)

        # Find a model voice directory: model_dir itself, or its first child
        # that contains a .safetensors file.
        def _assets(d: Path):
            safes = list(d.glob("*.safetensors"))
            if safes and (d / "config.json").exists():
                style = d / "style_vectors.npy"
                return safes[0], d / "config.json", style
            return None

        candidate = _assets(self.model_dir)
        if candidate is None:
            for child in sorted(self.model_dir.glob("*")):
                if child.is_dir():
                    candidate = _assets(child)
                    if candidate:
                        break
        if candidate is None:
            raise FileNotFoundError(
                f"no Style-Bert-VITS2 model assets under {self.model_dir} "
                "(expected <voice>/*.safetensors + config.json + "
                "style_vectors.npy). Set SBV2_MODEL_DIR or pass model_dir.")
        model_path, config_path, style_path = candidate
        self._model = TTSModel(model_path=model_path, config_path=config_path,
                               style_vec_path=style_path, device=self.device)

    def synthesize(self, text: str, lang: str, voice: str,
                   out_path: Path) -> Path:
        import numpy as np
        from style_bert_vits2.constants import Languages

        language = Languages.JP if lang.startswith("ja") else Languages.EN
        pieces = []
        sr = None
        for chunk in _chunk_text(text) or [text]:
            kwargs = {"language": language}
            # `voice` may name a style baked into the model; ignore if unknown.
            if voice and voice not in ("default", "", None):
                kwargs["style"] = voice
            try:
                sr, audio = self._model.infer(text=chunk, **kwargs)
            except Exception:
                sr, audio = self._model.infer(text=chunk, language=language)
            pieces.append(np.asarray(audio))
        if not pieces:
            sr, audio = self._model.infer(text=" ", language=language)
            pieces = [np.asarray(audio)]
        combined = np.concatenate(pieces) if len(pieces) > 1 else pieces[0]
        return _write_wav_int16(out_path, sr, combined)


class GptSovitsEngine:
    name = "gpt-sovits"

    def __init__(self, repo_dir: "Path | str | None" = None,
                 device: str = "cuda"):
        self.repo_dir = Path(repo_dir) if repo_dir else None
        self.device = device
        # Few-shot voice cloning is configured per-call via `voice` (a path to
        # a reference wav + transcript). Sessions are cached per voice.
        self._sessions: dict = {}

    def synthesize(self, text: str, lang: str, voice: str,
                   out_path: Path) -> Path:
        raise NotImplementedError(
            "GPT-SoVITS engine not wired on this host yet — Style-Bert-VITS2 is "
            "the active engine. See module docstring for the cloning seam.")


def resolve_voice_sample(voices_dir: Path, voice_id: str) -> Path | None:
    """Locate a cloning sample under audiobook-maker style voice folders."""
    voice_dir = voices_dir / voice_id
    sample_path = voice_dir / "sample.wav"
    if sample_path.exists():
        return sample_path
    if voice_dir.is_dir():
        for f in voice_dir.iterdir():
            if f.suffix.lower() in (".wav", ".mp3"):
                return f
    embedding_path = voice_dir / "embedding.pt"
    if embedding_path.exists():
        try:
            import torch

            emb = torch.load(str(embedding_path), map_location="cpu")
            if isinstance(emb, dict) and "sample_path" in emb:
                candidate = Path(emb["sample_path"])
                if candidate.exists():
                    return candidate
                candidate_rel = voice_dir / emb["sample_path"]
                if candidate_rel.exists():
                    return candidate_rel
        except Exception:
            pass
    return None


class XttsV2Engine:
    """Offline EN TTS via Coqui XTTS v2 + voice samples (audiobook-maker layout)."""

    name = "xtts-v2"

    def __init__(self, voices_dir: "Path | str | None" = None,
                 device: str | None = None,
                 default_voice: str | None = None):
        import os

        raw = voices_dir or os.environ.get("XTTS_VOICES_DIR", "")
        self.voices_dir = Path(raw) if raw else None
        self.device = device or os.environ.get("XTTS_DEVICE", "cuda")
        self.default_voice = default_voice or os.environ.get(
            "EN_TTS_VOICE", "angie.F")
        self._model = None

    def _load(self) -> None:
        if self._model is not None:
            return
        from TTS.api import TTS

        use_gpu = self.device.startswith("cuda")
        self._model = TTS(
            model_name="tts_models/multilingual/multi-dataset/xtts_v2",
            gpu=use_gpu,
            progress_bar=False,
        )

    def synthesize(self, text: str, lang: str, voice: str,
                   out_path: Path) -> Path:
        import os
        import tempfile

        import numpy as np
        import soundfile as sf

        if not self.voices_dir or not self.voices_dir.is_dir():
            raise FileNotFoundError(
                "XTTS_VOICES_DIR must point at audiobook-maker tortoise/voices "
                "(voice folders with sample.wav). Set env XTTS_VOICES_DIR.")
        self._load()
        vid = voice if voice not in ("default", "", None) else self.default_voice
        sample = resolve_voice_sample(self.voices_dir, vid)
        if sample is None:
            raise FileNotFoundError(
                f"no XTTS voice sample for {vid!r} under {self.voices_dir}")
        tts_lang = "en" if lang.startswith("en") or lang == "en" else lang
        pieces: list = []
        sr = None
        for chunk in _chunk_text(text, limit=250) or [text]:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                tmp_path = tmp.name
            try:
                self._model.tts_to_file(
                    text=chunk,
                    speaker_wav=str(sample),
                    file_path=tmp_path,
                    language=tts_lang,
                )
                audio, sr = sf.read(tmp_path)
                pieces.append(np.asarray(audio))
            finally:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
        combined = np.concatenate(pieces) if len(pieces) > 1 else pieces[0]
        return _write_wav_int16(out_path, sr, combined)


class RoutingTtsEngine:
    """Route JP and EN synthesis to different backends (SBV2 + XTTS v2)."""

    def __init__(self, jp_engine, en_engine):
        self.jp = jp_engine
        self.en = en_engine
        self.name = f"jp:{jp_engine.name},en:{en_engine.name}"

    def synthesize(self, text: str, lang: str, voice: str,
                   out_path: Path) -> Path:
        eng = self.jp if lang in ("jp", "ja") or lang.startswith("ja") else self.en
        return eng.synthesize(text, lang, voice, out_path)

