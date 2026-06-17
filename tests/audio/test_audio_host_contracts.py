"""HOST audio contract tests — real WhisperX + Style-Bert-VITS2 on GPU.

Skipped in CI (no GPU/models). On the RTX 5090 host these lock Bucket B
audio seams against regressions. Run explicitly:

  pytest tests/audio/test_audio_host_contracts.py --run-slow -q

Requires: whisperx, SBV2_MODEL_DIR, HF_HUB_DISABLE_SYMLINKS=1 on Windows.
"""
import os
import shutil
import wave
from pathlib import Path

import pytest

pytest.importorskip("whisperx")

ROOT = Path(__file__).resolve().parent.parent.parent
EN_AUDIO = ROOT / "testdata" / "audio" / "en_sample.wav"
PARAGRAPHS = [
    "It was an April morning.",
    "Cherry blossom petals danced in front of the school gate.",
    "Short.",
]


@pytest.fixture(scope="module")
def en_audio_path(tmp_path_factory):
    """Copy sample to ASCII-only temp path (ffmpeg breaks on Gyōkan unicode)."""
    if not EN_AUDIO.exists():
        pytest.skip(f"missing {EN_AUDIO}")
    dest = tmp_path_factory.mktemp("audio") / "en_sample.wav"
    shutil.copy(EN_AUDIO, dest)
    return dest


@pytest.fixture(scope="module")
def whisper_aligner():
    from parallel_reader.audio.whisperx_aligner import WhisperXAligner
    return WhisperXAligner()


@pytest.mark.slow
def test_whisperx_aligner_contract(whisper_aligner, en_audio_path):
    result = whisper_aligner.align(en_audio_path, PARAGRAPHS, "en")
    assert [a.paragraph_index for a in result] == [0, 1, 2]
    prev_end = 0
    for a in result:
        assert a.start_ms >= prev_end
        assert a.end_ms > a.start_ms
        prev_end = a.end_ms
        for w in a.words:
            assert a.start_ms <= w.start_ms < w.end_ms <= a.end_ms


@pytest.fixture(scope="module")
def sbv2_engine():
    model_dir = os.environ.get("SBV2_MODEL_DIR", r"D:\gyokan-models\sbv2")
    if not Path(model_dir).is_dir():
        pytest.skip("SBV2_MODEL_DIR not present")
    pytest.importorskip("style_bert_vits2")
    from parallel_reader.audio.tts_engines import StyleBertVits2Engine
    return StyleBertVits2Engine(model_dir=model_dir)


@pytest.mark.slow
def test_style_bert_vits2_contract(sbv2_engine, tmp_path):
    out = sbv2_engine.synthesize(
        "星がきれいな夜だった。", "ja", "default", tmp_path / "jp.wav")
    assert out.exists()
    with wave.open(str(out), "rb") as w:
        assert w.getnframes() > 0
        assert w.getframerate() >= 8000
