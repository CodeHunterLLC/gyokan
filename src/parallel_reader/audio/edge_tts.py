"""Edge Neural TTS — Bing read-aloud (War Council / Copilot TTS pattern).

Works for **any** Edge neural locale — English, Japanese (`ja-JP-NanamiNeural`),
etc. Browsers cannot set the WS headers, so the PWA calls POST /tts on this API.
"""
from __future__ import annotations

import asyncio
import os

DEFAULT_VOICE_EN = os.environ.get("EDGE_TTS_VOICE_EN", "en-AU-WilliamMultilingualNeural")
DEFAULT_VOICE_JP = os.environ.get("EDGE_TTS_VOICE_JP", "ja-JP-KeitaNeural")


async def list_edge_voices(locale: str | None = None) -> list[dict]:
    """Return Edge voices, optionally filtered by locale prefix (e.g. ja-JP)."""
    import edge_tts

    voices = await edge_tts.list_voices()
    rows = []
    for v in voices:
        loc = v.get("Locale", "")
        if locale and not loc.startswith(locale):
            continue
        short = v.get("ShortName", "")
        friendly = v.get("FriendlyName") or v.get("Name") or short
        rows.append({
            "id": short,
            "label": friendly,
            "locale": loc,
            "gender": v.get("Gender", ""),
        })
    return rows


async def synthesize_edge_mp3(text: str, voice: str | None = None) -> bytes:
    """Return MP3 bytes for `text` using an Edge neural voice."""
    text = (text or "").strip()
    if not text:
        return b""
    import edge_tts

    voice = voice or DEFAULT_VOICE_EN
    chunks: list[bytes] = []
    communicate = edge_tts.Communicate(text, voice)
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            chunks.append(chunk["data"])
    return b"".join(chunks)


def synthesize_edge_mp3_sync(text: str, voice: str | None = None) -> bytes:
    return asyncio.run(synthesize_edge_mp3(text, voice))
