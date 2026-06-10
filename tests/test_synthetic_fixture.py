"""Synthetic book harness integrity (Spec §8)."""
import json
import zipfile
from pathlib import Path

from parallel_reader.epub.reader import parse_epub
from parallel_reader.tokenize.fixture import FixtureTokenizer

ROOT = Path(__file__).resolve().parent.parent
SYN = ROOT / "testdata" / "synthetic"


def _load(name):
    return json.loads((SYN / name).read_text(encoding="utf-8"))


def test_fixture_files_exist():
    for f in ["lexicon.json", "mini_jmdict.xml", "jp.json", "en.json",
              "liberty_log.json", "alignment_truth.json",
              "book_jp.epub", "book_en.epub"]:
        assert (SYN / f).exists(), f


def test_epubs_are_valid_zip_with_mimetype():
    for name in ["book_jp.epub", "book_en.epub"]:
        with zipfile.ZipFile(SYN / name) as z:
            infos = z.infolist()
            assert infos[0].filename == "mimetype"
            assert infos[0].compress_type == zipfile.ZIP_STORED
            assert z.read("mimetype") == b"application/epub+zip"
            assert "META-INF/container.xml" in z.namelist()


def test_epub_roundtrip_matches_source_json():
    jp = _load("jp.json")
    book = parse_epub(SYN / "book_jp.epub")
    assert book.language == "ja"
    assert len(book.chapters) == len(jp["chapters"])
    for pch, sch in zip(book.chapters, jp["chapters"]):
        assert [p.text for p in pch.paragraphs] == sch["paragraphs"]
    en = _load("en.json")
    ebook = parse_epub(SYN / "book_en.epub")
    for pch, sch in zip(ebook.chapters, en["chapters"]):
        assert [p.text for p in pch.paragraphs] == sch["paragraphs"]


def test_ruby_ground_truth_extracted():
    book = parse_epub(SYN / "book_jp.epub")
    first = book.chapters[0].paragraphs[0]
    assert first.ruby, "first paragraph of each chapter carries ruby markup"
    for r in first.ruby:
        assert r.reading
        assert first.text[r.char_start:r.char_end] == r.base
    sakura = [r for r in first.ruby if r.base == "桜"]
    assert sakura and sakura[0].reading == "さくら"


def test_alignment_truth_consistent_with_paragraph_counts():
    jp, en = _load("jp.json"), _load("en.json")
    truth = _load("alignment_truth.json")
    for ci, (jc, ec) in enumerate(zip(jp["chapters"], en["chapters"])):
        rows = [t for t in truth if t["chapter"] == ci]
        jp_covered = sorted(i for t in rows for i in t["jp"])
        en_covered = sorted(i for t in rows for i in t["en"])
        assert jp_covered == list(range(len(jc["paragraphs"])))
        assert en_covered == list(range(len(ec["paragraphs"])))


def test_liberty_log_types_and_relations():
    libs = _load("liberty_log.json")
    types = {l["type"] for l in libs}
    assert {"merge", "split", "drop", "addition", "localization",
            "register_shift", "softening", "intensification"} <= types
    truth = {(t["chapter"], tuple(t["jp"]), tuple(t["en"])): t["relation"]
             for t in _load("alignment_truth.json")}
    for l in libs:
        rel = truth[(l["chapter"], tuple(l["jp"]), tuple(l["en"]))]
        expected = {"merge": "merge", "split": "split",
                    "drop": "jp_only", "addition": "en_only"}.get(l["type"])
        if expected:
            assert rel == expected, (l, rel)


def test_tokenizer_full_coverage_strict():
    jp = _load("jp.json")
    tok = FixtureTokenizer.from_json(SYN / "lexicon.json", strict=True)
    for ch in jp["chapters"]:
        for p in ch["paragraphs"]:
            tokens = tok.tokenize(p)
            rebuilt = "".join(t.surface for t in tokens)
            assert rebuilt == p.replace(" ", "")
            for t in tokens:
                assert p[t.char_start:t.char_end] == t.surface


def test_tokenizer_token_quality():
    tok = FixtureTokenizer.from_json(SYN / "lexicon.json")
    tokens = tok.tokenize("星野ハルカは星見高校の二年生だ。")
    surfaces = [t.surface for t in tokens]
    assert surfaces == ["星野", "ハルカ", "は", "星見高校", "の", "二年生", "だ", "。"]
    by_surface = {t.surface: t for t in tokens}
    assert by_surface["星見高校"].pos == "proper-noun"
    assert by_surface["二年生"].reading_kana == "にねんせい"
    assert by_surface["二年生"].jmdict_id is not None
    assert by_surface["。"].pos == "punctuation"
    conj = tok.tokenize("ハルカは何も言わなかった。")
    t = [x for x in conj if x.surface == "言わなかった"][0]
    assert t.lemma == "言う" and t.conj_form == "negative past"
