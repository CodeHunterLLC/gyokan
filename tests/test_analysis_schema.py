import pytest

from parallel_reader.analysis.schema import (SchemaError, extract_json,
                                             parse_and_validate)

GOOD = {
    "alignment_groups": [{
        "group_id": 1,
        "translation_notes": [{"type": "localization", "note": "idiom swapped"}],
        "grammar_highlights": [{"char_start": 0, "char_end": 3,
                                "pattern": "〜たい", "explanation": "desire form."}],
        "nuance_flags": ["casual register"],
    }]
}


def test_valid_document_passes():
    out = parse_and_validate(__import__("json").dumps(GOOD), {1: 10})
    assert out[1]["translation_notes"][0]["type"] == "localization"


def test_extract_json_tolerates_fences_and_prose():
    import json
    text = "Sure! Here you go:\n```json\n" + json.dumps(GOOD) + "\n```\nHope it helps!"
    assert extract_json(text)["alignment_groups"][0]["group_id"] == 1
    text2 = "prefix " + json.dumps(GOOD) + " suffix"
    assert extract_json(text2)["alignment_groups"][0]["group_id"] == 1


def test_unknown_group_id_rejected():
    with pytest.raises(SchemaError, match="unknown group_id"):
        parse_and_validate(__import__("json").dumps(GOOD), {2: 10})


def test_missing_group_rejected():
    with pytest.raises(SchemaError, match="missing analysis"):
        parse_and_validate(__import__("json").dumps(GOOD), {1: 10, 2: 10})


def test_span_out_of_bounds_rejected():
    import copy, json
    bad = copy.deepcopy(GOOD)
    bad["alignment_groups"][0]["grammar_highlights"][0]["char_end"] = 99
    with pytest.raises(SchemaError, match="out of bounds"):
        parse_and_validate(json.dumps(bad), {1: 10})


def test_bad_note_type_rejected():
    import copy, json
    bad = copy.deepcopy(GOOD)
    bad["alignment_groups"][0]["translation_notes"][0]["type"] = "vibes"
    with pytest.raises(SchemaError, match="not in"):
        parse_and_validate(json.dumps(bad), {1: 10})


def test_unparseable_rejected_with_message():
    with pytest.raises(SchemaError):
        parse_and_validate("definitely { not json", {1: 10})
