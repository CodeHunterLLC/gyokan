"""Gemini REST client — WRITTEN-NOT-RUN (no egress in dev sandbox).

HANDOFF: verify with a single chapter of the synthetic book first
(scripts/run_live_analysis.py). Free-tier quota: stage4 is quota-resumable.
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
        self.model = model or os.environ.get("GEMINI_MODEL", "gemini-2.5-pro")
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
                                params={"key": self.api_key}, json=body,
                                timeout=self.timeout)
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
