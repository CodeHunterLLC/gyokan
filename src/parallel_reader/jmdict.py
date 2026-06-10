"""JMdict loader + token linker (SPEC §4 Stage 2).

Parses JMdict_e-format XML (works on testdata/synthetic/mini_jmdict.xml and on
the real ~60 MB JMdict_e download — host-machine work item). Provides:
- load_jmdict(path) -> JMdict
- JMdict.lookup(lemma, reading) -> entry or None (kanji match first, then reading)
- link_tokens(tokens, jmdict): fill token.jmdict_id where unset (longest-match
  multi-token expressions, then single-token lemma match)
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

from lxml import etree

from .tokenize.base import Token


@dataclass
class JMdictEntry:
    jmdict_id: int
    kanji: Optional[str]
    reading: str
    pos: str
    glosses: List[str]


class JMdict:
    def __init__(self, entries: List[JMdictEntry]):
        self.entries = entries
        self.by_kanji: Dict[str, JMdictEntry] = {}
        self.by_reading: Dict[str, JMdictEntry] = {}
        for e in entries:
            if e.kanji and e.kanji not in self.by_kanji:
                self.by_kanji[e.kanji] = e
            if e.reading not in self.by_reading:
                self.by_reading[e.reading] = e
        self._max_expr_len = max((len(e.kanji) for e in entries if e.kanji), default=1)

    def lookup(self, lemma: str, reading: str = "") -> Optional[JMdictEntry]:
        if lemma in self.by_kanji:
            return self.by_kanji[lemma]
        if lemma in self.by_reading:
            return self.by_reading[lemma]
        if reading and reading in self.by_reading:
            return self.by_reading[reading]
        return None


def load_jmdict(path: "Path | str") -> JMdict:
    entries: List[JMdictEntry] = []
    # iterparse: the real JMdict_e is ~60MB / 200k entries; don't load the tree.
    # resolve_entities=False: real JMdict uses entities for <pos>; we keep raw names.
    for _, el in etree.iterparse(str(path), tag="entry",
                                 resolve_entities=False, load_dtd=False):
        seq = int(el.findtext("ent_seq"))
        kanji = el.findtext("k_ele/keb")
        reading = el.findtext("r_ele/reb") or ""
        pos = el.findtext("sense/pos") or ""
        glosses = [g.text for g in el.findall("sense/gloss") if g.text]
        entries.append(JMdictEntry(seq, kanji, reading, pos, glosses))
        el.clear()
    return JMdict(entries)


def link_tokens(tokens: List[Token], jmdict: JMdict) -> List[Token]:
    """Fill jmdict_id where missing. Multi-token longest-match first (SPEC §4):
    a run of consecutive token surfaces matching one JMdict kanji entry links
    all run tokens to that entry."""
    n = len(tokens)
    i = 0
    while i < n:
        t = tokens[i]
        if t.jmdict_id is not None or t.pos in ("punctuation", "unknown"):
            i += 1
            continue
        matched = False
        max_run = min(4, n - i)
        for run in range(max_run, 1, -1):
            expr = "".join(tokens[k].surface for k in range(i, i + run))
            e = jmdict.by_kanji.get(expr)
            if e:
                for k in range(i, i + run):
                    tokens[k].jmdict_id = e.jmdict_id
                i += run
                matched = True
                break
        if matched:
            continue
        e = jmdict.lookup(t.lemma or t.surface, t.reading_kana)
        if e:
            t.jmdict_id = e.jmdict_id
        i += 1
    return tokens


def entry_rows(jmdict: JMdict):
    """Rows for the bundle's jmdict_entry table (only what the book references
    is stored — the PWA reads glosses straight from the bundle)."""
    for e in jmdict.entries:
        yield (e.jmdict_id, e.kanji, e.reading, e.pos,
               json.dumps(e.glosses, ensure_ascii=False))
