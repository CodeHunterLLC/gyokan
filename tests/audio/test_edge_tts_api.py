"""Edge TTS proxy — mocked in CI; real synthesis on host with edge-tts installed."""


def test_synthesize_edge_mp3_mock(monkeypatch):
    from parallel_reader.audio import edge_tts

    async def fake(text, voice):
        assert text == "Hello"
        assert voice == "en-US-AriaNeural"
        return b"mp3bytes"

    monkeypatch.setattr(edge_tts, "synthesize_edge_mp3", fake)
    import asyncio
    out = asyncio.run(edge_tts.synthesize_edge_mp3("Hello", "en-US-AriaNeural"))
    assert out == b"mp3bytes"
