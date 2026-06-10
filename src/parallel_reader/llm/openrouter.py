"""OpenRouter client (free-model fallback) — endpoint/shape verified against
openrouter.ai docs 2026-06-10. Free ids carry the :free suffix; current good
options: qwen/qwen3-235b-a22b:free, qwen/qwen3.6-plus-preview:free (1M ctx).
Set via OPENROUTER_MODEL."""
from __future__ import annotations

import os
from typing import Optional

import requests

from .base import BadResponseError, QuotaError, TransportError

API = "https://openrouter.ai/api/v1/chat/completions"


class OpenRouterClient:
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None,
                 timeout: float = 120.0):
        self.api_key = api_key or os.environ.get("OPENROUTER_API_KEY", "")
        self.model = model or os.environ.get("OPENROUTER_MODEL",
                                             "qwen/qwen3-235b-a22b:free")
        self.timeout = timeout
        self.name = f"openrouter:{self.model}"
        if not self.api_key:
            raise TransportError("OPENROUTER_API_KEY not set")

    def generate(self, prompt: str, *, system: Optional[str] = None,
                 json_mode: bool = False) -> str:
        messages = ([{"role": "system", "content": system}] if system else [])
        messages.append({"role": "user", "content": prompt})
        body = {"model": self.model, "messages": messages, "temperature": 0.2}
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        try:
            res = requests.post(
                API, json=body, timeout=self.timeout,
                headers={"Authorization": f"Bearer {self.api_key}"})
        except requests.RequestException as e:
            raise TransportError(repr(e)) from e
        if res.status_code == 429:
            raise QuotaError("openrouter 429")
        if res.status_code >= 500:
            raise TransportError(f"openrouter {res.status_code}")
        if res.status_code != 200:
            raise BadResponseError(f"openrouter {res.status_code}: {res.text[:300]}")
        try:
            return res.json()["choices"][0]["message"]["content"]
        except (KeyError, IndexError, ValueError) as e:
            raise BadResponseError(f"openrouter malformed payload: {e!r}") from e
