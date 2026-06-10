"""Anki export — activates after `pip install genanki`."""
import sqlite3
import zipfile

import pytest

pytest.importorskip("genanki")

from parallel_reader.srs.anki_export import export_apkg  # noqa: E402

CARD = {"id": "c1", "book_id": "synthetic", "deleted": False,
        "fields": {"surface": "言わなかった", "lemma": "言う", "reading": "いう",
                   "glosses": ["to say"], "sentence": "何も言わなかった。",
                   "sentence_translation": "Said nothing.",
                   "source": "星見高校の屋上で"}}


def test_apkg_is_valid_anki_package(tmp_path):
    out = export_apkg([CARD], tmp_path / "deck.apkg")
    with zipfile.ZipFile(out) as z:
        names = z.namelist()
        assert any(n.startswith("collection.anki2") for n in names)
        z.extract("collection.anki2", tmp_path)
    db = sqlite3.connect(tmp_path / "collection.anki2")
    notes = db.execute("SELECT flds FROM notes").fetchall()
    assert len(notes) == 1
    assert "言う" in notes[0][0]
    db.close()
