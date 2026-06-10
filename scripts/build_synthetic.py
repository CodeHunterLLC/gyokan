#!/usr/bin/env python3
"""Build the synthetic test book (Spec §8) from testdata/synthetic/source.yaml.

Outputs (all committed, in testdata/synthetic/):
  lexicon.json          — FixtureTokenizer lexicon (with synthetic jmdict ids)
  mini_jmdict.xml       — JMdict_e-format snapshot covering the fixture vocabulary
  jp.json / en.json     — flat chapter/paragraph lists (builder ground truth)
  liberty_log.json      — every planted liberty with final paragraph indices
  alignment_truth.json  — ground-truth alignment map (relation per pair)
  book_jp.epub / book_en.epub — valid EPUB3s (JP includes <ruby> ground truth)
"""
import json
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "testdata" / "synthetic"))

import lexicon_data as L  # noqa: E402
from parallel_reader.epub.writer import BookDoc, ChapterDoc, write_epub  # noqa: E402
from parallel_reader.tokenize.fixture import FixtureTokenizer  # noqa: E402

OUT = ROOT / "testdata" / "synthetic"
KANJI_RE = re.compile(r"[一-鿿]")


def build_lexicon():
    seq = {}
    for i, lemma in enumerate(sorted(L.LEMMAS)):
        seq[lemma] = 5000001 + i
    entries = []
    inflecting = {s[1] for s in L.SURFACES}
    for lemma, (reading, pos, gloss) in L.LEMMAS.items():
        entries.append({
            "surface": lemma, "lemma": lemma, "reading": reading, "pos": pos,
            "conj_type": None,
            "conj_form": "dictionary" if lemma in inflecting or pos == "verb" else None,
            "jmdict_id": seq[lemma],
        })
    for surface, lemma, reading, conj_type, conj_form in L.SURFACES:
        base = L.LEMMAS[lemma]
        entries.append({
            "surface": surface, "lemma": lemma, "reading": reading, "pos": base[1],
            "conj_type": conj_type, "conj_form": conj_form, "jmdict_id": seq[lemma],
        })
    # dedupe (lemma rows may repeat a SURFACES row, e.g. 来る)
    seen, unique = set(), []
    for e in entries:
        if e["surface"] not in seen:
            seen.add(e["surface"])
            unique.append(e)
    return {"entries": unique}, seq


def build_mini_jmdict(seq):
    out = ['<?xml version="1.0" encoding="UTF-8"?>', "<JMdict>"]
    for lemma in sorted(L.LEMMAS):
        reading, pos, gloss = L.LEMMAS[lemma]
        out.append("<entry>")
        out.append(f"<ent_seq>{seq[lemma]}</ent_seq>")
        if KANJI_RE.search(lemma) or any(0x30A0 <= ord(c) <= 0x30FF for c in lemma):
            out.append(f"<k_ele><keb>{escape(lemma)}</keb></k_ele>")
        out.append(f"<r_ele><reb>{escape(reading)}</reb></r_ele>")
        out.append(f"<sense><pos>{escape(pos)}</pos><gloss>{escape(gloss)}</gloss></sense>")
        out.append("</entry>")
    out.append("</JMdict>")
    return "\n".join(out)


def ruby_html(text, tok):
    parts, cursor = [], 0
    for t in tok.tokenize(text):
        parts.append(escape(text[cursor:t.char_start]))
        if t.pos not in ("punctuation", "unknown") and KANJI_RE.search(t.surface):
            parts.append(f"<ruby>{escape(t.surface)}<rt>{escape(t.reading_kana)}</rt></ruby>")
        else:
            parts.append(escape(t.surface))
        cursor = t.char_end
    parts.append(escape(text[cursor:]))
    return "".join(parts)


def main():
    src = yaml.safe_load((OUT / "source.yaml").read_text(encoding="utf-8"))
    lexicon, seq = build_lexicon()
    (OUT / "lexicon.json").write_text(
        json.dumps(lexicon, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "mini_jmdict.xml").write_text(build_mini_jmdict(seq), encoding="utf-8")
    tok = FixtureTokenizer({e["surface"]: e for e in lexicon["entries"]}, strict=True)

    jp_book = {"title": src["meta"]["title_jp"], "chapters": []}
    en_book = {"title": src["meta"]["title_en"], "chapters": []}
    liberties, truth = [], []

    for ci, ch in enumerate(src["chapters"]):
        jp_ch = {"title": ch["title_jp"], "paragraphs": []}
        en_ch = {"title": ch["title_en"], "paragraphs": []}
        for item in ch["items"]:
            jps, ens = item.get("jp") or [], item.get("en") or []
            jp_idx = list(range(len(jp_ch["paragraphs"]),
                                len(jp_ch["paragraphs"]) + len(jps)))
            en_idx = list(range(len(en_ch["paragraphs"]),
                                len(en_ch["paragraphs"]) + len(ens)))
            jp_ch["paragraphs"].extend(jps)
            en_ch["paragraphs"].extend(ens)
            relation = {(1, 1): "1to1", (2, 1): "merge", (1, 2): "split",
                        (1, 0): "jp_only", (0, 1): "en_only"}[(len(jps), len(ens))]
            truth.append({"chapter": ci, "jp": jp_idx, "en": en_idx,
                          "relation": relation})
            for lib in item.get("liberties", []):
                liberties.append({"chapter": ci, "jp": jp_idx, "en": en_idx,
                                  "type": lib["type"], "note": lib["note"]})
        # strict coverage check — every JP paragraph must tokenize fully
        for p in jp_ch["paragraphs"]:
            tok.tokenize(p)
        jp_book["chapters"].append(jp_ch)
        en_book["chapters"].append(en_ch)

    (OUT / "jp.json").write_text(json.dumps(jp_book, ensure_ascii=False, indent=1),
                                 encoding="utf-8")
    (OUT / "en.json").write_text(json.dumps(en_book, ensure_ascii=False, indent=1),
                                 encoding="utf-8")
    (OUT / "liberty_log.json").write_text(
        json.dumps(liberties, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "alignment_truth.json").write_text(
        json.dumps(truth, ensure_ascii=False, indent=1), encoding="utf-8")

    jp_doc = BookDoc(title=jp_book["title"], lang="ja", author="synthetic-fixture",
                     identifier="urn:synthetic:jp:v1")
    for ch in jp_book["chapters"]:
        paras = [ruby_html(p, tok) if i == 0 else escape(p)
                 for i, p in enumerate(ch["paragraphs"])]
        jp_doc.chapters.append(ChapterDoc(title=ch["title"], paragraphs_html=paras))
    write_epub(jp_doc, OUT / "book_jp.epub")

    en_doc = BookDoc(title=en_book["title"], lang="en", author="synthetic-fixture",
                     identifier="urn:synthetic:en:v1")
    for ch in en_book["chapters"]:
        en_doc.chapters.append(ChapterDoc(
            title=ch["title"], paragraphs_html=[escape(p) for p in ch["paragraphs"]]))
    write_epub(en_doc, OUT / "book_en.epub")

    n_jp = sum(len(c["paragraphs"]) for c in jp_book["chapters"])
    n_en = sum(len(c["paragraphs"]) for c in en_book["chapters"])
    print(f"OK: {n_jp} JP / {n_en} EN paragraphs, {len(liberties)} liberties, "
          f"{len(lexicon['entries'])} lexicon entries")


if __name__ == "__main__":
    main()
