"""Analysis JSON schema + validator (SPEC §4 Stage 4).

Hand-rolled (pydantic/jsonschema not installable in the sandbox) with precise
error messages — they are fed back to the model in the repair re-prompt.

Document shape:
{
  "alignment_groups": [
    {
      "group_id": int,                       # must match a prompt group
      "translation_notes": [ {"type": str, "note": str}, ... ],
        # type ∈ TYPES; what was restructured/localized/dropped/… + rationale
      "grammar_highlights": [
        {"char_start": int, "char_end": int,  # offsets into the JP paragraph
         "pattern": str, "explanation": str}, ... ],
      "nuance_flags": [ str, ... ]
    }, ...
  ]
}
"""
from __future__ import annotations

import json
import re
from typing import Dict, List, Tuple

NOTE_TYPES = {"restructure", "merge", "split", "drop", "addition",
              "localization", "register_shift", "softening",
              "intensification", "idiom", "cultural", "other"}


class SchemaError(ValueError):
    pass


def extract_json(text: str) -> dict:
    """Tolerant extraction: strict parse first, then the largest {...} block
    (models love prose wrappers and markdown fences)."""
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except json.JSONDecodeError as e:
                raise SchemaError(f"unparseable JSON: {e}") from e
        raise SchemaError("no JSON object found in response")


def _req(obj: dict, key: str, typ, where: str):
    if key not in obj:
        raise SchemaError(f"{where}: missing required key {key!r}")
    if not isinstance(obj[key], typ):
        raise SchemaError(
            f"{where}: {key!r} must be {typ.__name__}, got {type(obj[key]).__name__}")
    return obj[key]


def validate_analysis(doc: dict,
                      expected: Dict[int, int]) -> Dict[int, dict]:
    """Validate a parsed analysis document.

    expected: {group_id: jp_text_length} for every group sent in the prompt
    (length bounds grammar-highlight spans; 0 for groups with no JP side).
    Returns {group_id: cleaned group dict}.
    """
    if not isinstance(doc, dict):
        raise SchemaError("top level must be a JSON object")
    groups = _req(doc, "alignment_groups", list, "top level")
    seen: Dict[int, dict] = {}
    for i, g in enumerate(groups):
        where = f"alignment_groups[{i}]"
        if not isinstance(g, dict):
            raise SchemaError(f"{where}: must be an object")
        gid = _req(g, "group_id", int, where)
        if gid not in expected:
            raise SchemaError(f"{where}: unknown group_id {gid}")
        if gid in seen:
            raise SchemaError(f"{where}: duplicate group_id {gid}")
        notes = _req(g, "translation_notes", list, where)
        for j, nt in enumerate(notes):
            w = f"{where}.translation_notes[{j}]"
            if not isinstance(nt, dict):
                raise SchemaError(f"{w}: must be an object")
            t = _req(nt, "type", str, w)
            if t not in NOTE_TYPES:
                raise SchemaError(
                    f"{w}: type {t!r} not in {sorted(NOTE_TYPES)}")
            note = _req(nt, "note", str, w)
            if not note.strip():
                raise SchemaError(f"{w}: note must be non-empty")
        highlights = _req(g, "grammar_highlights", list, where)
        jp_len = expected[gid]
        for j, h in enumerate(highlights):
            w = f"{where}.grammar_highlights[{j}]"
            if not isinstance(h, dict):
                raise SchemaError(f"{w}: must be an object")
            cs = _req(h, "char_start", int, w)
            ce = _req(h, "char_end", int, w)
            if not (0 <= cs < ce <= max(jp_len, 1)):
                raise SchemaError(
                    f"{w}: span [{cs},{ce}) out of bounds for JP text of "
                    f"length {jp_len}")
            if not _req(h, "pattern", str, w).strip():
                raise SchemaError(f"{w}: pattern must be non-empty")
            if not _req(h, "explanation", str, w).strip():
                raise SchemaError(f"{w}: explanation must be non-empty")
        flags = _req(g, "nuance_flags", list, where)
        for j, f in enumerate(flags):
            if not isinstance(f, str):
                raise SchemaError(f"{where}.nuance_flags[{j}]: must be a string")
        seen[gid] = {"translation_notes": notes,
                     "grammar_highlights": highlights, "nuance_flags": flags}
    missing = set(expected) - set(seen)
    if missing:
        raise SchemaError(
            f"missing analysis for group_ids: {sorted(missing)[:10]}")
    return seen


def parse_and_validate(text: str, expected: Dict[int, int]) -> Dict[int, dict]:
    return validate_analysis(extract_json(text), expected)
