"""Contract tests for AudioAligner / TTSEngine (SPEC §4 Stage 5).

Runs against the stubs in-sandbox. HOST: append the real implementations to
IMPLEMENTATIONS below (WhisperXAligner, StyleBertVits2Engine/GptSovitsEngine)
— they must pass UNCHANGED tests.
"""
import wave
from pathlib import Path

from parallel_reader.audio.stubs import StubAligner, StubTTSEngine

ALIGNERS = [StubAligner()]          # HOST: + WhisperXAligner(...)
TTS_ENGINES = [StubTTSEngine()]     # HOST: + real engines

PARAGRAPHS = ["It was an April morning.",
              "Cherry blossom petals danced in front of the school gate.",
              "Short."]


def test_aligner_one_alignment_per_paragraph_in_order():
    for aligner in ALIGNERS:
        result = aligner.align(Path("/nonexistent.m4b"), PARAGRAPHS, "en")
        assert [a.paragraph_index for a in result] == [0, 1, 2], aligner.name


def test_aligner_monotonic_nonoverlapping_spans():
    for aligner in ALIGNERS:
        result = aligner.align(Path("/nonexistent.m4b"), PARAGRAPHS, "en")
        prev_end = 0
        for a in result:
            assert a.start_ms >= prev_end, aligner.name
            assert a.end_ms > a.start_ms, aligner.name
            prev_end = a.end_ms


def test_aligner_word_spans_inside_paragraph_span():
    for aligner in ALIGNERS:
        result = aligner.align(Path("/nonexistent.m4b"), PARAGRAPHS, "en")
        for a in result:
            for w in a.words:
                assert a.start_ms <= w.start_ms < w.end_ms <= a.end_ms, aligner.name


def test_tts_writes_valid_wav(tmp_path):
    for engine in TTS_ENGINES:
        out = engine.synthesize("こんな夜は初めてだ。", "ja", "default",
                                tmp_path / f"{engine.name}.wav")
        assert out.exists(), engine.name
        with wave.open(str(out), "rb") as w:
            assert w.getnframes() > 0, engine.name
            assert w.getframerate() >= 8000, engine.name
