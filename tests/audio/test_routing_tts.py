"""Routing TTS engine — JP and EN backends split for compile-time audio."""
from pathlib import Path

from parallel_reader.audio.stubs import StubTTSEngine
from parallel_reader.audio.tts_engines import RoutingTtsEngine


def test_routing_tts_delegates_by_lang(tmp_path):
    calls = []

    class Spy(StubTTSEngine):
        def __init__(self, tag):
            super().__init__()
            self.tag = tag
            self.name = tag

        def synthesize(self, text, lang, voice, out_path):
            calls.append((self.tag, lang, voice, text))
            return super().synthesize(text, lang, voice, out_path)

    router = RoutingTtsEngine(Spy("jp"), Spy("en"))
    out_jp = tmp_path / "jp.wav"
    out_en = tmp_path / "en.wav"
    router.synthesize("こんにちは", "jp", "default", out_jp)
    router.synthesize("Hello", "en", "angie.F", out_en)
    assert calls[0][0] == "jp" and calls[0][1] == "jp"
    assert calls[1][0] == "en" and calls[1][1] == "en"
    assert out_jp.exists() and out_en.exists()
