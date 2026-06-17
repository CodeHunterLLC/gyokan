"""Fallback chain (SPEC §4 Stage 4): Gemini → OpenRouter → local Qwen.

- Transport/BadResponse errors: fall through to the next client.
- QuotaError: fall through too, BUT if *all* clients are exhausted/failed and
  at least one failure was quota, raise QuotaError (stage4 pauses & resumes).
- Returns (text, client_name) so analysis_source records the producer.
"""
from __future__ import annotations

from typing import List, Optional, Tuple

from .base import LLMClient, LLMError, QuotaError


class ChainClient:
    def __init__(self, clients: List[LLMClient]):
        if not clients:
            raise ValueError("empty chain")
        self.clients = clients
        self.name = "chain(" + ",".join(c.name for c in clients) + ")"

    def generate_with_source(self, prompt: str, *, system: Optional[str] = None,
                             json_mode: bool = False) -> Tuple[str, str]:
        errors = []
        saw_quota = False
        for client in self.clients:
            try:
                text = client.generate(prompt, system=system, json_mode=json_mode)
                return text, client.name
            except QuotaError as e:
                saw_quota = True
                errors.append(f"{client.name}: {e}")
            except LLMError as e:
                errors.append(f"{client.name}: {e}")
        detail = "; ".join(errors)
        if saw_quota:
            raise QuotaError(f"all clients failed, quota involved: {detail}")
        raise LLMError(f"all clients failed: {detail}")

    def generate(self, prompt: str, *, system: Optional[str] = None,
                 json_mode: bool = False) -> str:
        return self.generate_with_source(prompt, system=system,
                                         json_mode=json_mode)[0]


def build_analysis_chain() -> ChainClient:
    """Compile-time chain per SPEC §7 (cloud-first). Skips unconfigured clients."""
    from .gemini import GeminiClient
    from .ollama import OllamaClient
    from .openrouter import OpenRouterClient
    from .base import TransportError
    clients = []
    for ctor in (GeminiClient, OpenRouterClient):
        try:
            clients.append(ctor())
        except TransportError:
            pass   # key not set
    clients.append(OllamaClient())
    return ChainClient(clients)


def build_ask_chain() -> ChainClient:
    """Live /ask chain: Gemini → OpenRouter (cloud-only; Ollama removed — too slow)."""
    from .gemini import GeminiClient
    from .openrouter import OpenRouterClient
    from .base import TransportError
    clients = []
    for ctor in (GeminiClient, OpenRouterClient):
        try:
            clients.append(ctor())
        except TransportError:
            pass
    if not clients:
        raise TransportError("no /ask LLM configured — set GEMINI_API_KEY or OPENROUTER_API_KEY")
    return ChainClient(clients)
