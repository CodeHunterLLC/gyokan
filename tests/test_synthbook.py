"""Synthetic book engine: validation, repair loop, artifact derivation,
and full pipeline compile of a generated book."""
import json
from pathlib import Path

import pytest

from parallel_reader.epub.reader import parse_epub
from parallel_reader.llm.chain import ChainClient
from parallel_reader.llm.mock import SequenceMock, StaticMock
from parallel_reader.synthbook import (derive_artifacts, generate_book,
                                       validate_master)

ROOT = Path(__file__).resolve().parent.parent
SYN = ROOT / "testdata" / "synthetic"

# A tiny valid master source, deliberately reusing fixture-lexicon vocabulary
# so FixtureTokenizer/ruby work on it end-to-end.
MINI = {
    "meta": {"title_jp": "夜の約束", "title_en": "The Night Promise",
             "author": "synthetic-generator"},
    "chapters": [{
        "title_jp": "第一章　星",
        "title_en": "Chapter 1: Stars",
        "items": [
            {"jp": ["ハルカは空を見上げた。"],
             "en": ["Haruka looked up at the sky."]},
            {"jp": ["「星が好きですか」とレンは聞いた。", "ハルカはうなずいた。"],
             "en": ["\"Do you like the stars?\" Ren asked, and Haruka nodded."],
             "liberties": [{"type": "merge",
                            "note": "Question and nod merged into one EN sentence."}]},
            {"jp": ["「雨が降ろうと槍が降ろうと、約束だ」"],
             "en": ["\"Come hell or high water, it's a promise.\""],
             "liberties": [{"type": "localization",
                            "note": "Rain-and-spears idiom localized."}]},
            {"jp": ["遠くで虫の声がした。"], "en": [],
             "liberties": [{"type": "drop", "note": "Ambience dropped."}]},
            {"jp": ["「来年も、一緒に見ましょう」とハルカは言った。"],
             "en": ["\"Let's watch again next year.\"",
                    "\"Together,\" said Haruka."],
             "liberties": [{"type": "split", "note": "Line split for beat."}]},
            {"jp": [], "en": ["The night, for once, felt kind."],
             "liberties": [{"type": "addition", "note": "Translator-added line."}]},
        ],
    }],
}


def test_validate_accepts_mini():
    assert validate_master(MINI) == []


def test_validate_catches_shape_and_liberty_mismatches():
    import copy
    bad = copy.deepcopy(MINI)
    bad["chapters"][0]["items"][1]["liberties"][0]["type"] = "split"  # is merge
    probs = validate_master(bad)
    assert any("doesn't match shape" in p for p in probs)
    bad2 = copy.deepcopy(MINI)
    bad2["chapters"][0]["items"][3]["liberties"] = []   # drop without log
    assert any("implies 'drop'" in p for p in validate_master(bad2))
    bad3 = copy.deepcopy(MINI)
    bad3["chapters"][0]["items"][0]["jp"] = ["one", "two", "three"]
    assert any("unsupported shape" in p for p in validate_master(bad3))
    bad4 = copy.deepcopy(MINI)
    bad4["chapters"][0]["items"][0]["en"] = ["日本語が混ざった English"]
    assert any("contains Japanese" in p for p in validate_master(bad4))
    bad5 = copy.deepcopy(MINI)
    del bad5["chapters"][0]["items"][1]   # lose the only merge
    assert any("missing required liberty types" in p
               for p in validate_master(bad5))


def test_generate_book_repair_loop():
    good = json.dumps(MINI, ensure_ascii=False)
    chain = ChainClient([SequenceMock(["nope { not json", good])])
    doc = generate_book(chain, theme="t", chapters=1)
    assert doc["meta"]["title_jp"] == "夜の約束"


def test_generate_book_fails_after_repairs():
    chain = ChainClient([StaticMock("still { not json")])
    with pytest.raises(ValueError, match="generation failed"):
        generate_book(chain, theme="t", chapters=1)


def test_generate_book_vocab_clause_in_prompt():
    captured = {}

    class Capture:
        name = "cap"
        def generate(self, prompt, *, system=None, json_mode=False):
            captured["prompt"] = prompt
            return json.dumps(MINI, ensure_ascii=False)

    generate_book(ChainClient([Capture()]), theme="t", chapters=1,
                  vocab=["星", "空", "見る"])
    assert "VOCABULARY CONSTRAINT" in captured["prompt"]
    assert "星、空、見る" in captured["prompt"]


def test_derive_artifacts_and_full_pipeline_compile(tmp_path):
    from parallel_reader.tokenize.fixture import FixtureTokenizer
    tok = FixtureTokenizer.from_json(SYN / "lexicon.json")
    out = tmp_path / "gen"
    stats = derive_artifacts(MINI, out, tokenizer=tok,
                             identifier_prefix="urn:synthetic:mini")
    assert stats == {"jp_paragraphs": 6, "en_paragraphs": 6,
                     "liberties": 5, "groups": 6}
    for f in ("jp.json", "en.json", "liberty_log.json",
              "alignment_truth.json", "book_jp.epub", "book_en.epub"):
        assert (out / f).exists()
    book = parse_epub(out / "book_jp.epub")
    assert book.chapters[0].paragraphs[0].ruby      # ruby ground truth present
    truth = json.loads((out / "alignment_truth.json").read_text("utf-8"))
    assert [t["relation"] for t in truth] == \
        ["1to1", "merge", "1to1", "jp_only", "split", "en_only"]

    # the generated book compiles through the real pipeline
    from parallel_reader.pipeline.runner import PipelineConfig
    from parallel_reader.pipeline.runner import compile as run_compile
    cfg = PipelineConfig(
        jp_epub=out / "book_jp.epub", en_epub=out / "book_en.epub",
        bundle_path=tmp_path / "gen.sqlite", tokenizer="fixture",
        lexicon_path=SYN / "lexicon.json", jmdict_path=SYN / "mini_jmdict.xml",
        embedder="lexicon", analysis=False)
    b = run_compile(cfg, log=lambda s: None)
    assert b.db.execute(
        "SELECT COUNT(*) c FROM paragraph").fetchone()["c"] == 12
    rels = {r["relation"] for r in
            b.db.execute("SELECT DISTINCT relation FROM alignment")}
    assert "jp_only" in rels and "en_only" in rels
    b.close()


def test_derive_artifacts_coverage_failure_lists_unknowns(tmp_path):
    from parallel_reader.tokenize.fixture import FixtureTokenizer
    tok = FixtureTokenizer.from_json(SYN / "lexicon.json")
    import copy
    src = copy.deepcopy(MINI)
    src["chapters"][0]["items"][0]["jp"] = ["宇宙船が爆発した。"]   # not in lexicon
    with pytest.raises(ValueError, match="unknown spans"):
        derive_artifacts(src, tmp_path / "x", tokenizer=tok)
