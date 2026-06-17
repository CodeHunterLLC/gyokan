"""Pipeline orchestration (SPEC §4): idempotent, resumable stages.

Each stage:
- is skipped when its pipeline_stage status is 'done'
- clears its own output tables before writing (safe rerun after failure)
- marks itself 'running' → 'done'/'failed'
"""
from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional

from ..bundle import Bundle
from ..llm.base import QuotaError
from . import (finalize, stage1_structure, stage2_tokenize, stage3_align,
               stage4_analysis, stage5_audio)

PIPELINE_VERSION = "0.1.0"


@dataclass
class PipelineConfig:
    jp_epub: Path
    en_epub: Path
    bundle_path: Path
    tokenizer: str = "fixture"            # fixture | fugashi
    lexicon_path: Optional[Path] = None   # required for fixture tokenizer
    jmdict_path: Optional[Path] = None
    embedder: str = "lexicon"             # lexicon | labse
    llm_chain: Optional[object] = None    # test seam; None -> build_analysis_chain()
    analysis: bool = True                 # False skips stage4 (Phase 1/2 compiles)
    # --- stage 5 (audio) ---
    audio: bool = False                   # False skips stage5 entirely
    en_audiobook: Optional[Path] = None   # m4b/mp3 -> WhisperX path
    audio_dir: Optional[Path] = None      # default: <bundle>.audio/
    aligner: str = "stub"                 # stub | whisperx (HOST)
    tts_engine: str = "stub"              # stub | style-bert-vits2 | gpt-sovits
    jp_tts_engine: Optional[str] = None   # default: tts_engine
    en_tts_engine: Optional[str] = None   # default: EN_TTS_ENGINE or xtts-v2
    tts_voice: str = "default"
    en_tts_voice: Optional[str] = None    # default: EN_TTS_VOICE or angie.F
    tts_langs: tuple = ("jp",)
    aligner_obj: Optional[object] = None  # test seams
    tts_obj: Optional[object] = None
    title_jp: Optional[str] = None
    title_en: Optional[str] = None
    force_stages: List[str] = field(default_factory=list)


KANA_RE = re.compile(r"[ぁ-んァ-ヶ]")


def stage0_intake(bundle: Bundle, cfg: PipelineConfig):
    """Validate inputs: readable zips, EPUB mimetype, plausible language."""
    from ..epub.reader import parse_epub
    for path, want_lang in ((cfg.jp_epub, "jp"), (cfg.en_epub, "en")):
        if not Path(path).exists():
            raise FileNotFoundError(path)
        with zipfile.ZipFile(str(path)) as z:
            if z.read("mimetype") != b"application/epub+zip":
                raise ValueError(f"{path}: not an EPUB (bad mimetype)")
            if any(n.endswith("encryption.xml") for n in z.namelist()):
                raise ValueError(f"{path}: encrypted/DRM EPUB not supported")
        book = parse_epub(path)
        sample = " ".join(p.text for ch in book.chapters
                          for p in ch.paragraphs[:5])[:2000]
        kana_ratio = len(KANA_RE.findall(sample)) / max(1, len(sample))
        detected = "jp" if kana_ratio > 0.1 else "en"
        if detected != want_lang:
            raise ValueError(
                f"{path}: language looks like {detected!r}, expected {want_lang!r}")


STAGES: List[tuple] = [
    ("stage0_intake", stage0_intake),
    ("stage1_structure", None),   # bound below to avoid circular import noise
    ("stage2_tokenize", None),
    ("stage3_align", None),
    ("stage4_analysis", None),    # Phase 3
    ("stage5_audio", None),       # Phase 4 — HOST/GPU, registered but skipped
    ("finalize", None),
]


def _resolve(name: str) -> Callable:
    return {
        "stage0_intake": stage0_intake,
        "stage1_structure": stage1_structure.run,
        "stage2_tokenize": stage2_tokenize.run,
        "stage3_align": stage3_align.run,
        "stage4_analysis": _stage4,
        "stage5_audio": _stage5,
        "finalize": finalize.run,
    }[name]


def _stage4(bundle: Bundle, cfg: PipelineConfig):
    if not cfg.analysis:
        return "skipped (analysis disabled)"
    return stage4_analysis.run(bundle, cfg)


def _stage5(bundle: Bundle, cfg: PipelineConfig):
    if not cfg.audio:
        return "skipped (audio disabled; enable with audio=True / --audio)"
    return stage5_audio.run(bundle, cfg)


def compile(cfg: PipelineConfig, log: Callable[[str], None] = print) -> Bundle:
    bundle = Bundle(cfg.bundle_path)
    for name, _ in STAGES:
        fn = _resolve(name)
        status = bundle.stage_status(name)
        if status == "done" and name not in cfg.force_stages:
            log(f"[{name}] already done — skipping")
            continue
        log(f"[{name}] running…")
        bundle.set_stage(name, "running")
        try:
            detail = fn(bundle, cfg) or ""
            bundle.set_stage(name, "done", str(detail))
            log(f"[{name}] done {('— ' + str(detail)) if detail else ''}")
        except QuotaError as e:
            # SPEC §4: rate-limit aware — keep partial work, resume later.
            bundle.set_stage(name, "failed", f"quota_exhausted: {e}")
            log(f"[{name}] PAUSED on quota exhaustion — rerun compile to resume")
            return bundle
        except Exception as e:
            bundle.set_stage(name, "failed", repr(e))
            log(f"[{name}] FAILED: {e!r}")
            raise
    return bundle
