"""Gemini REST client — WRITTEN-NOT-RUN in the sandbox, but VERIFIED against
ai.google.dev docs (2026-06-10): x-goog-api-key header auth, v1beta endpoint,
contents/parts body, systemInstruction, generationConfig.responseMimeType,
response at candidates[0].content.parts[0].text.

Models (2026-06): gemini-2.5-flash / gemini-2.5-pro are stable aliases;
gemini-3-flash-preview / gemini-3.1-pro-preview are newer. Free-tier limits
were cut in late 2025 — check the AI Studio dashboard and pick via GEMINI_MODEL.
HANDOFF: verify live with scripts/run_live_analysis.py (stage4 is quota-resumable).
"""
from __future__ import annotations

import os
from typing import Optional

import requests

from .base import BadResponseError, QuotaError, TransportError

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class GeminiClient:
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None,
                 timeout: float = 120.0):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "")
        self.model = model or os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
        self.timeout = timeout
        self.name = f"gemini:{self.model}"
        if not self.api_key:
            raise TransportError("GEMINI_API_KEY not set")

    def generate(self, prompt: str, *, system: Optional[str] = None,
                 json_mode: bool = False) -> str:
        body = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2},
        }
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        if json_mode:
            body["generationConfig"]["responseMimeType"] = "application/json"
        try:
            res = requests.post(API.format(model=self.model),
                                headers={"x-goog-api-key": self.api_key},
                                json=body, timeout=self.timeout)
        except requests.RequestException as e:
            raise TransportError(repr(e)) from e
        if res.status_code == 429:
            raise QuotaError(f"gemini 429: {res.text[:300]}")
        if res.status_code >= 500:
            raise TransportError(f"gemini {res.status_code}")
        if res.status_code != 200:
            raise BadResponseError(f"gemini {res.status_code}: {res.text[:300]}")
        try:
            return res.json()["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, ValueError) as e:
            raise BadResponseError(f"gemini malformed payload: {e!r}") from e
