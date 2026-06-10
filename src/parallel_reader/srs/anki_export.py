"""Anki .apkg export (SPEC decision #6: genanki keeps Anki users happy).

build_notes() is framework-free and TESTED. export_apkg() needs genanki
(host: pip install genanki) — WRITTEN-NOT-RUN.
"""
from __future__ import annotations

from pathlib import Path
from typing import List

MODEL_ID = 1607392319_01 % (1 << 31)     # stable, arbitrary
DECK_ID = 2059400110_01 % (1 << 31)

FIELDS = ["Expression", "Reading", "Gloss", "Sentence", "SentenceTranslation",
          "Source"]

TEMPLATE_FRONT = "{{Expression}}<br><span class=sentence>{{Sentence}}</span>"
TEMPLATE_BACK = ("{{FrontSide}}<hr id=answer>{{Reading}}<br>{{Gloss}}<br>"
                 "<span class=sentence>{{SentenceTranslation}}</span>"
                 "<br><span class=source>{{Source}}</span>")


def build_notes(cards: List[dict]) -> List[List[str]]:
    """Card dicts (sync/store shape) → ordered Anki field lists. Skips deleted
    cards and cards without an expression."""
    notes = []
    for c in cards:
        if c.get("deleted"):
            continue
        f = c.get("fields", {})
        expr = f.get("lemma") or f.get("surface") or ""
        if not expr:
            continue
        notes.append([
            expr,
            f.get("reading", ""),
            "; ".join(f.get("glosses", [])) if isinstance(f.get("glosses"), list)
            else (f.get("glosses") or ""),
            f.get("sentence", ""),
            f.get("sentence_translation", ""),
            f.get("source", c.get("book_id") or ""),
        ])
    return notes


def export_apkg(cards: List[dict], out_path: "Path | str",
                deck_name: str = "Parallel Reader") -> Path:
    """HOST: pip install genanki. Until then raises RuntimeError."""
    try:
        import genanki
    except ImportError as e:
        raise RuntimeError(
            "genanki not installed — Anki export is host-machine work "
            "(see HANDOFF.md)") from e
    model = genanki.Model(
        MODEL_ID, "Parallel Reader",
        fields=[{"name": n} for n in FIELDS],
        templates=[{"name": "Recognition", "qfmt": TEMPLATE_FRONT,
                    "afmt": TEMPLATE_BACK}],
        css=".sentence { font-size: 0.9em; color: #555; } "
            ".source { font-size: 0.8em; color: #999; }")
    deck = genanki.Deck(DECK_ID, deck_name)
    for fields in build_notes(cards):
        deck.add_note(genanki.Note(model=model, fields=fields))
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    genanki.Package(deck).write_to_file(str(out_path))
    return out_path
