"""LLM client protocol + typed errors (SPEC §4 Stage 4, §7)."""
from __future__ import annotations

from typing import Optional, Protocol


class LLMError(Exception):
    """Base for client failures."""


class QuotaError(LLMError):
    """Rate limit / quota exhausted (HTTP 429 or provider-specific)."""


class TransportError(LLMError):
    """Network / 5xx / timeout."""


class BadResponseError(LLMError):
    """Provider answered but the payload is unusable."""


class LLMClient(Protocol):
    name: str   # recorded as analysis_source / ask_cache.model

    def generate(self, prompt: str, *, system: Optional[str] = None,
                 json_mode: bool = False) -> str:
        ...
