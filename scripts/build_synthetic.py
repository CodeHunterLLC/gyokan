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
from parallel_reader.synthbook import derive_artifacts  # noqa: E402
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


def main():
    src = yaml.safe_load((OUT / "source.yaml").read_text(encoding="utf-8"))
    lexicon, seq = build_lexicon()
    (OUT / "lexicon.json").write_text(
        json.dumps(lexicon, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "mini_jmdict.xml").write_text(build_mini_jmdict(seq), encoding="utf-8")
    tok = FixtureTokenizer({e["surface"]: e for e in lexicon["entries"]})
    stats = derive_artifacts(src, OUT, tokenizer=tok)
    print(f"OK: {stats['jp_paragraphs']} JP / {stats['en_paragraphs']} EN "
          f"paragraphs, {stats['liberties']} liberties, "
          f"{len(lexicon['entries'])} lexicon entries")


if __name__ == "__main__":
    main()
