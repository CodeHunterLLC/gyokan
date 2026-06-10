"""Deterministic mock clients for tests (no network, schema-valid output)."""
from __future__ import annotations

import json
import re
from typing import Optional

from .base import BadResponseError, QuotaError, TransportError


class EchoAnalysisMock:
    """Parses the alignment-map JSON embedded in the analysis prompt and emits
    schema-valid commentary for every group — exercising prompt assembly,
    validation and persistence end-to-end without a network."""
    name = "mock:echo-analysis"

    def __init__(self, garble_first_n: int = 0):
        self._garble = garble_first_n   # emit invalid JSON for first N calls

    def generate(self, prompt: str, *, system: Optional[str] = None,
                 json_mode: bool = False) -> str:
        if self._garble > 0:
            self._garble -= 1
            return "Sure! Here is the analysis you asked for:\n{not json"
        m = re.search(r"ALIGNMENT_MAP_JSON:\n(\[.*?\])\nEND_ALIGNMENT_MAP",
                      prompt, re.S)
        if not m:
            raise BadResponseError("mock: no alignment map in prompt")
        groups = json.loads(m.group(1))
        out = []
        for g in groups:
            jp_text = " ".join(g.get("jp_texts", []))
            note_type = {"jp_only": "drop", "en_only": "addition",
                         "merge": "merge", "split": "split"}.get(g["relation"])
            notes = []
            if note_type:
                notes.append({"type": note_type,
                              "note": f"[mock] {note_type} detected for group {g['group_id']}."})
            elif g.get("confidence", 1.0) < 0.5:
                notes.append({"type": "localization",
                              "note": "[mock] low-confidence pair; translator likely localized."})
            highlights = []
            if jp_text:
                highlights.append({
                    "char_start": 0,
                    "char_end": min(2, len(jp_text)),
                    "pattern": "[mock] topic particle",
                    "explanation": "[mock] in-context explanation."})
            out.append({
                "group_id": g["group_id"],
                "translation_notes": notes,
                "grammar_highlights": highlights,
                "nuance_flags": ["[mock] neutral register"],
            })
        return json.dumps({"alignment_groups": out}, ensure_ascii=False)


class StaticMock:
    name = "mock:static"

    def __init__(self, text: str, name: str = "mock:static"):
        self._text = text
        self.name = name

    def generate(self, prompt: str, *, system: Optional[str] = None,
                 json_mode: bool = False) -> str:
        return self._text


class FailingMock:
    def __init__(self, exc_type=TransportError, name: str = "mock:failing"):
        self._exc = exc_type
        self.name = name

    def generate(self, prompt: str, *, system: Optional[str] = None,
                 json_mode: bool = False) -> str:
        raise self._exc(f"{self.name} always fails")


class QuotaAfterNMock:
    """Succeeds N times (delegating to inner), then raises QuotaError forever."""

    def __init__(self, inner, n: int):
        self._inner = inner
        self._left = n
        self.name = f"mock:quota-after-{n}({inner.name})"

    def generate(self, prompt: str, *, system: Optional[str] = None,
                 json_mode: bool = False) -> str:
        if self._left <= 0:
            raise QuotaError(f"{self.name}: quota exhausted")
        self._left -= 1
        return self._inner.generate(prompt, system=system, json_mode=json_mode)


class SequenceMock:
    """Returns queued responses in order (repair-loop tests)."""

    def __init__(self, responses, name: str = "mock:sequence"):
        self._responses = list(responses)
        self.name = name

    def generate(self, prompt: str, *, system: Optional[str] = None,
                 json_mode: bool = False) -> str:
        if not self._responses:
            raise BadResponseError(f"{self.name}: out of queued responses")
        return self._responses.pop(0)
