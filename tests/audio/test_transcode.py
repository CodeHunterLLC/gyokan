"""Real ffmpeg transcode tests (ffmpeg present in sandbox)."""
from pathlib import Path

from parallel_reader.audio.stubs import StubTTSEngine
from parallel_reader.audio.transcode import (probe, transcode_audiobook,
                                             wav_duration_ms)


def test_wav_duration(tmp_path):
    wav = StubTTSEngine().synthesize("x", "ja", "v", tmp_path / "a.wav")
    assert abs(wav_duration_ms(wav) - 1000) <= 5


def test_transcode_wav_to_m4a(tmp_path):
    wav = StubTTSEngine().synthesize("x", "ja", "v", tmp_path / "a.wav")
    info = transcode_audiobook(wav, tmp_path / "out" / "book.m4a")
    assert (tmp_path / "out" / "book.m4a").exists()
    assert info["codec"] == "aac"
    assert 800 <= info["duration_ms"] <= 1300


def test_probe_reports_codec(tmp_path):
    wav = StubTTSEngine().synthesize("x", "ja", "v", tmp_path / "a.wav")
    info = probe(wav)
    assert info["codec"].startswith("pcm")
