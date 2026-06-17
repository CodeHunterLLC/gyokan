"""Stage 5 — audio pass (SPEC §4): FULL orchestration, engine-agnostic.

Runs today against the stub engines (tests do exactly that); on the host the
same code runs WhisperX + a real TTS engine by switching cfg.aligner /
cfg.tts_engine. Layout (the "audio pack", SPEC: separate from text bundle):

    <bundle>.audio/
        en/book.m4a              transcoded audiobook (when m4b provided)
        jp/p<paragraph_id>.wav   per-paragraph TTS
        en/p<paragraph_id>.wav   per-paragraph EN TTS (no-m4b path)

audio_segment.file_ref holds paths relative to the audio pack root.
Idempotent: clears its rows; existing TTS wavs are reused (cheap resume) —
delete the audio dir to force regeneration.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from ..audio.transcode import transcode_audiobook, wav_duration_ms


def make_aligner(cfg):
    obj = getattr(cfg, "aligner_obj", None)
    if obj is not None:
        return obj
    name = getattr(cfg, "aligner", "stub")
    if name == "stub":
        from ..audio.stubs import StubAligner
        return StubAligner()
    if name == "whisperx":
        from ..audio.whisperx_aligner import WhisperXAligner
        return WhisperXAligner()
    raise ValueError(f"unknown aligner {name!r}")


def _instantiate_tts(name: str):
    if name == "stub":
        from ..audio.stubs import StubTTSEngine
        return StubTTSEngine()
    if name == "style-bert-vits2":
        from ..audio.tts_engines import StyleBertVits2Engine
        return StyleBertVits2Engine()
    if name == "gpt-sovits":
        from ..audio.tts_engines import GptSovitsEngine
        return GptSovitsEngine()
    if name == "xtts-v2":
        from ..audio.tts_engines import XttsV2Engine
        return XttsV2Engine()
    raise ValueError(f"unknown tts engine {name!r}")


def make_tts(cfg):
    import os

    obj = getattr(cfg, "tts_obj", None)
    if obj is not None:
        return obj
    jp_name = getattr(cfg, "jp_tts_engine", None) or getattr(
        cfg, "tts_engine", "stub")
    en_override = getattr(cfg, "en_tts_engine", None)
    if en_override:
        en_name = en_override
    elif jp_name == "stub":
        en_name = "stub"
    else:
        en_name = os.environ.get("EN_TTS_ENGINE", "xtts-v2")
    if jp_name == en_name:
        return _instantiate_tts(jp_name)
    from ..audio.tts_engines import RoutingTtsEngine
    return RoutingTtsEngine(_instantiate_tts(jp_name), _instantiate_tts(en_name))


def _paragraphs(db, lang):
    return db.execute(
        "SELECT p.id, p.text FROM paragraph p JOIN chapter c ON c.id=p.chapter_id"
        " WHERE p.lang=? ORDER BY c.idx, p.idx", (lang,)).fetchall()


def run(bundle, cfg) -> str:
    db = bundle.db
    audio_dir = Path(getattr(cfg, "audio_dir", None) or
                     Path(str(cfg.bundle_path).removesuffix(".sqlite") + ".audio"))
    audio_dir.mkdir(parents=True, exist_ok=True)
    details = []

    with db:
        db.execute("DELETE FROM audio_segment")

    # --- EN: forced alignment of provided audiobook ---------------------
    en_audiobook = getattr(cfg, "en_audiobook", None)
    if en_audiobook:
        book_file = audio_dir / "en" / "book.m4a"
        if not book_file.exists():
            transcode_audiobook(en_audiobook, book_file)
        rows = _paragraphs(db, "en")
        aligner = make_aligner(cfg)
        aligned = aligner.align(book_file, [r["text"] for r in rows], "en")
        with db:
            for r, a in zip(rows, aligned):
                words = [[w.word, w.start_ms, w.end_ms] for w in a.words]
                db.execute(
                    "INSERT INTO audio_segment(paragraph_id,lang,source,file_ref,"
                    "start_ms,end_ms,tts_voice,words_json) VALUES(?,?,?,?,?,?,?,?)",
                    (r["id"], "en", "m4b", "en/book.m4a", a.start_ms, a.end_ms,
                     None, json.dumps(words) if words else None))
        details.append(f"en:m4b {len(rows)} segments ({aligner.name})")

    # --- per-paragraph TTS ----------------------------------------------
    tts_langs = list(getattr(cfg, "tts_langs", ("jp",)))
    if en_audiobook and "en" in tts_langs:
        tts_langs.remove("en")          # m4b wins (SPEC: TTS path when no m4b)
    if tts_langs:
        tts = make_tts(cfg)
        voice_jp = getattr(cfg, "tts_voice", "default")
        voice_en = getattr(cfg, "en_tts_voice", None) or os.environ.get(
            "EN_TTS_VOICE", "angie.F")
        for lang in tts_langs:
            rows = _paragraphs(db, lang)
            n = 0
            with db:
                for r in rows:
                    rel = f"{lang}/p{r['id']}.wav"
                    out = audio_dir / rel
                    voice = voice_jp if lang == "jp" else voice_en
                    if not out.exists():            # cheap resume
                        tts.synthesize(r["text"], "ja" if lang == "jp" else "en",
                                       voice, out)
                    db.execute(
                        "INSERT INTO audio_segment(paragraph_id,lang,source,"
                        "file_ref,start_ms,end_ms,tts_voice,words_json)"
                        " VALUES(?,?,?,?,?,?,?,?)",
                        (r["id"], lang, "tts", rel, 0, wav_duration_ms(out),
                         voice, None))
                    n += 1
            details.append(f"{lang}:tts {n} clips ({tts.name})")
    return "; ".join(details) or "no audio inputs configured"
