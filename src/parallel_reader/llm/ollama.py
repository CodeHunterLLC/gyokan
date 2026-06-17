"""Ollama client for live /ask (SPEC §7: Qwen3 32B local-first).

UNREACHABLE-BY-DEFAULT in the dev sandbox (kickoff instruction): short connect
timeout so the /ask fallback chain moves on fast. HANDOFF: live test on host.
"""
from __future__ import annotations

import os
from typing import Optional

import requests

from .base import BadResponseError, TransportError


class OllamaClient:
    def __init__(self, base_url: Optional[str] = None, model: Optional[str] = None,
                 timeout: Optional[float] = None, connect_timeout: float = 2.0):
        self.base_url = (base_url or os.environ.get(
            "OLLAMA_BASE_URL", "http://localhost:11434")).rstrip("/")
        self.model = model or os.environ.get("OLLAMA_MODEL", "qwen3:32b")
        read_timeout = timeout if timeout is not None else float(
            os.environ.get("OLLAMA_TIMEOUT", "180"))
        self.timeout = (connect_timeout, read_timeout)
        self.name = f"ollama:{self.model}"

    def generate(self, prompt: str, *, system: Optional[str] = None,
                 json_mode: bool = False) -> str:
        messages = ([{"role": "system", "content": system}] if system else [])
        messages.append({"role": "user", "content": prompt})
        body = {"model": self.model, "messages": messages, "stream": False}
        if json_mode:
            body["format"] = "json"
        try:
            res = requests.post(f"{self.base_url}/api/chat", json=body,
                                timeout=self.timeout)
        except requests.RequestException as e:
            raise TransportError(f"ollama unreachable: {e!r}") from e
        if res.status_code != 200:
            raise BadResponseError(f"ollama {res.status_code}: {res.text[:300]}")
        try:
            return res.json()["message"]["content"]
        except (KeyError, ValueError) as e:
            raise BadResponseError(f"ollama malformed payload: {e!r}") from e
