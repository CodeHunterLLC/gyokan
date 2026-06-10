import json

from parallel_reader.srs.anki_export import build_notes
from parallel_reader.srs.sync import SrsStore


def _card(cid="c1", updated="2026-06-10T10:00:00Z", **over):
    base = {"id": cid, "book_id": "synthetic", "token_ref": 42,
            "paragraph_ref": 7,
            "front_config": {"type": "cloze"},
            "fields": {"surface": "言わなかった", "lemma": "言う",
                       "reading": "いう", "glosses": ["to say"],
                       "sentence": "ハルカは何も言わなかった。",
                       "sentence_translation": "Haruka said nothing.",
                       "source": "星見高校の屋上で"},
            "fsrs_state": {"stability": 3.7, "difficulty": 5.2, "reps": 1,
                           "lapses": 0, "interval_days": 4},
            "due": "2026-06-14T00:00:00Z", "deleted": False,
            "updated_at": updated}
    base.update(over)
    return base


def test_sync_roundtrip(tmp_path):
    store = SrsStore(tmp_path / "srs.sqlite")
    res = store.sync({"device_id": "phone", "cards": [_card()],
                      "review_logs": [{"id": "r1", "card_id": "c1",
                                       "reviewed_at": "2026-06-10T10:00:00Z",
                                       "rating": 3, "fsrs_snapshot": {}}]})
    assert res["applied"] == 1 and res["ignored"] == 0
    assert len(res["cards"]) == 1
    assert res["cards"][0]["fields"]["lemma"] == "言う"
    assert store.review_count() == 1


def test_last_write_wins(tmp_path):
    store = SrsStore(tmp_path / "srs.sqlite")
    store.sync({"device_id": "phone", "cards": [_card()]})
    # stale update from another device: ignored
    stale = _card(updated="2026-06-09T00:00:00Z",
                  fsrs_state={"stability": 99})
    res = store.sync({"device_id": "desktop", "cards": [stale]})
    assert res["ignored"] == 1
    assert res["cards"][0]["fsrs_state"]["stability"] == 3.7
    # newer update wins
    newer = _card(updated="2026-06-11T00:00:00Z",
                  fsrs_state={"stability": 7.7})
    res = store.sync({"device_id": "desktop", "cards": [newer]})
    assert res["applied"] == 1
    assert res["cards"][0]["fsrs_state"]["stability"] == 7.7


def test_review_logs_idempotent(tmp_path):
    store = SrsStore(tmp_path / "srs.sqlite")
    log = {"id": "r1", "card_id": "c1", "reviewed_at": "2026-06-10T10:00:00Z",
           "rating": 4, "fsrs_snapshot": {"stability": 1.0}}
    store.sync({"device_id": "p", "review_logs": [log]})
    store.sync({"device_id": "p", "review_logs": [log]})   # repeat send
    assert store.review_count() == 1


def test_soft_delete_propagates(tmp_path):
    store = SrsStore(tmp_path / "srs.sqlite")
    store.sync({"device_id": "p", "cards": [_card()]})
    store.sync({"device_id": "p", "cards": [
        _card(updated="2026-06-12T00:00:00Z", deleted=True)]})
    assert store.all_cards()[0]["deleted"] is True


def test_build_notes_shapes_and_skips():
    cards = [_card(),
             _card(cid="c2", deleted=True),
             _card(cid="c3", fields={})]
    notes = build_notes(cards)
    assert len(notes) == 1
    expr, reading, gloss, sentence, trans, source = notes[0]
    assert expr == "言う" and reading == "いう" and gloss == "to say"
    assert "言わなかった" in sentence
    assert trans == "Haruka said nothing."
