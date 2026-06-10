"""Synthetic book engine (SPEC §8 + §11 open item: generator prompt design).

Two halves:
1. derive_artifacts(): master source dict -> the full fixture set (paragraph
   JSONs, liberty log, alignment ground truth, EPUB pair). Shared by the
   hand-written fixture (scripts/build_synthetic.py) and generated books.
2. generate_book(): LLM-driven generation of NEW master sources — JP-first,
   deliberate logged liberties — with schema validation, repair loop, and an
   optional vocabulary-constraint loop against a FixtureTokenizer lexicon.
   Live generation is HOST work (needs an LLM); the machinery is mock-tested.

Master source schema (== testdata/synthetic/source.yaml, JSON-friendly):
{
  "meta": {"title_jp": str, "title_en": str, "author": str},
  "chapters": [
    {"title_jp": str, "title_en": str,
     "items": [
       {"jp": [str, ...0-2], "en": [str, ...0-2],
        "liberties": [{"type": str, "note": str}, ...]}  # optional
     ]}
  ]
}
Relation is derived from list lengths: 1/1, 2/1 merge, 1/2 split,
1/0 jp_only (drop), 0/1 en_only (addition).
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from xml.sax.saxutils import escape

from .analysis.schema import SchemaError, extract_json
from .epub.writer import BookDoc, ChapterDoc, write_epub

KANJI_RE = re.compile(r"[一-鿿]")
KANA_RE = re.compile(r"[ぁ-んァ-ヶ]")
LIBERTY_TYPES = {"merge", "split", "drop", "addition", "localization",
                 "register_shift", "softening", "intensification"}
RELATION_BY_SHAPE = {(1, 1): "1to1", (2, 1): "merge", (1, 2): "split",
                     (1, 0): "jp_only", (0, 1): "en_only"}


# --------------------------------------------------------------------------
# Half 1 — derive fixture artifacts from a master source
# --------------------------------------------------------------------------

def derive_artifacts(src: dict, out_dir: "Path | str",
                     tokenizer=None,
                     identifier_prefix: str = "urn:synthetic") -> dict:
    """Write jp.json/en.json/liberty_log.json/alignment_truth.json + EPUBs.

    tokenizer: optional FixtureTokenizer — when given, the first paragraph of
    each chapter gets <ruby> ground truth and every JP paragraph is checked
    for strict lexicon coverage (raises ValueError listing unknown spans).
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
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
            truth.append({"chapter": ci, "jp": jp_idx, "en": en_idx,
                          "relation": RELATION_BY_SHAPE[(len(jps), len(ens))]})
            for lib in item.get("liberties", []):
                liberties.append({"chapter": ci, "jp": jp_idx, "en": en_idx,
                                  "type": lib["type"], "note": lib["note"]})
        if tokenizer is not None:
            unknown = []
            for p in jp_ch["paragraphs"]:
                for t in tokenizer.tokenize(p):
                    if t.pos == "unknown":
                        unknown.append(t.surface)
            if unknown:
                raise ValueError(
                    f"lexicon coverage failure, unknown spans: "
                    f"{sorted(set(unknown))[:30]}")
        jp_book["chapters"].append(jp_ch)
        en_book["chapters"].append(en_ch)

    def dump(name, obj):
        (out / name).write_text(
            json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")

    dump("jp.json", jp_book)
    dump("en.json", en_book)
    dump("liberty_log.json", liberties)
    dump("alignment_truth.json", truth)

    jp_doc = BookDoc(title=jp_book["title"], lang="ja",
                     author=src["meta"].get("author", "synthetic"),
                     identifier=f"{identifier_prefix}:jp:v1")
    for ch in jp_book["chapters"]:
        paras = [(_ruby_html(p, tokenizer) if i == 0 and tokenizer else escape(p))
                 for i, p in enumerate(ch["paragraphs"])]
        jp_doc.chapters.append(ChapterDoc(title=ch["title"],
                                          paragraphs_html=paras))
    write_epub(jp_doc, out / "book_jp.epub")

    en_doc = BookDoc(title=en_book["title"], lang="en",
                     author=src["meta"].get("author", "synthetic"),
                     identifier=f"{identifier_prefix}:en:v1")
    for ch in en_book["chapters"]:
        en_doc.chapters.append(ChapterDoc(
            title=ch["title"],
            paragraphs_html=[escape(p) for p in ch["paragraphs"]]))
    write_epub(en_doc, out / "book_en.epub")

    return {"jp_paragraphs": sum(len(c["paragraphs"]) for c in jp_book["chapters"]),
            "en_paragraphs": sum(len(c["paragraphs"]) for c in en_book["chapters"]),
            "liberties": len(liberties), "groups": len(truth)}


def _ruby_html(text: str, tokenizer) -> str:
    parts, cursor = [], 0
    for t in tokenizer.tokenize(text):
        parts.append(escape(text[cursor:t.char_start]))
        if t.pos not in ("punctuation", "unknown") and KANJI_RE.search(t.surface):
            parts.append(f"<ruby>{escape(t.surface)}"
                         f"<rt>{escape(t.reading_kana)}</rt></ruby>")
        else:
            parts.append(escape(t.surface))
        cursor = t.char_end
    parts.append(escape(text[cursor:]))
    return "".join(parts)


# --------------------------------------------------------------------------
# Half 2 — LLM generation of new master sources
# --------------------------------------------------------------------------

GENERATOR_SYSTEM = """You are generating a SYNTHETIC test book for a parallel-reading \
pipeline: a short Japanese-first "light novel" plus a deliberately \
liberty-taking official-style English translation, with every liberty logged. \
This is ground truth for automated evals — accuracy of the LOG matters more \
than literary quality.

Rules:
- Write natural, simple Japanese (intermediate-learner level), JP FIRST; the \
EN translation reads like a professional localization.
- Take DELIBERATE liberties and log every one. Required types and meanings:
  merge: 2 JP paragraphs -> 1 EN (jp list has 2 items, en has 1)
  split: 1 JP -> 2 EN (jp 1, en 2)
  drop: JP paragraph absent from EN (jp 1, en 0)
  addition: EN paragraph with no JP source (jp 0, en 1)
  localization: idiom/cultural reference replaced (1/1 + liberty entry)
  register_shift: politeness/formality changed (1/1 + liberty entry)
  softening / intensification: tone weakened/strengthened (1/1 + liberty entry)
- Paragraphs are SHORT (1-3 simple sentences). Dialogue uses 「」 in JP.
- Respond with STRICT JSON ONLY matching the schema in the user message."""

GENERATOR_TEMPLATE = """Write a synthetic book:
- Title/theme seed: {theme}
- {chapters} chapters, ~{paragraphs} JP paragraphs per chapter
- Liberty quota PER CHAPTER (minimum): 1 merge, 1 split, 1 drop, 1 addition,
  and at least {intra} of: localization / register_shift / softening /
  intensification (each logged on its 1/1 item)
{vocab_clause}
Schema (STRICT JSON, no markdown):
{{"meta": {{"title_jp": str, "title_en": str, "author": "synthetic-generator"}},
 "chapters": [{{"title_jp": str, "title_en": str,
   "items": [{{"jp": [str], "en": [str],
               "liberties": [{{"type": str, "note": str}}]}}]}}]}}
- "liberties" may be omitted for faithful 1/1 items.
- Structural liberties (merge/split/drop/addition) MUST have matching jp/en
  list lengths AND a liberty entry explaining what was done.
- Every liberty note: 1 sentence, concrete, in English."""

VOCAB_CLAUSE = """- VOCABULARY CONSTRAINT: build every Japanese sentence ONLY from these
  surface forms (plus punctuation): {vocab}
  Conjugate only into forms present in the list."""

MAX_REPAIR_ATTEMPTS = 2


def validate_master(doc: dict, min_chapters: int = 1) -> List[str]:
    """Return a list of problems (empty == valid). Permissive on counts,
    strict on structure + liberty/shape consistency + language plausibility."""
    probs: List[str] = []
    if not isinstance(doc, dict):
        return ["top level must be an object"]
    meta = doc.get("meta")
    if not isinstance(meta, dict) or not meta.get("title_jp") \
            or not meta.get("title_en"):
        probs.append("meta.title_jp / meta.title_en required")
    chapters = doc.get("chapters")
    if not isinstance(chapters, list) or len(chapters) < min_chapters:
        return probs + [f"chapters must be a list of >= {min_chapters}"]
    for ci, ch in enumerate(chapters):
        where = f"chapters[{ci}]"
        if not isinstance(ch, dict) or not isinstance(ch.get("items"), list):
            probs.append(f"{where}: needs title_jp/title_en/items")
            continue
        types_seen = set()
        for ii, item in enumerate(ch["items"]):
            w = f"{where}.items[{ii}]"
            if not isinstance(item, dict):
                probs.append(f"{w}: must be an object")
                continue
            jps = item.get("jp") or []
            ens = item.get("en") or []
            if not isinstance(jps, list) or not isinstance(ens, list):
                probs.append(f"{w}: jp/en must be lists")
                continue
            shape = (len(jps), len(ens))
            if shape not in RELATION_BY_SHAPE:
                probs.append(f"{w}: unsupported shape jp={len(jps)} "
                             f"en={len(ens)} (allowed: 1/1, 2/1, 1/2, 1/0, 0/1)")
                continue
            for t in jps:
                if not isinstance(t, str) or not t.strip():
                    probs.append(f"{w}: empty JP paragraph")
                elif len(KANA_RE.findall(t)) + len(KANJI_RE.findall(t)) \
                        < max(2, len(t) // 4):
                    probs.append(f"{w}: JP text doesn't look Japanese: {t[:30]!r}")
            for t in ens:
                if not isinstance(t, str) or not t.strip():
                    probs.append(f"{w}: empty EN paragraph")
                elif KANA_RE.search(t) or KANJI_RE.search(t):
                    probs.append(f"{w}: EN text contains Japanese: {t[:30]!r}")
            libs = item.get("liberties", []) or []
            lib_types = set()
            for lib in libs:
                if not isinstance(lib, dict) or \
                        lib.get("type") not in LIBERTY_TYPES or \
                        not str(lib.get("note", "")).strip():
                    probs.append(f"{w}: bad liberty entry {lib!r}")
                else:
                    lib_types.add(lib["type"])
                    types_seen.add(lib["type"])
            rel = RELATION_BY_SHAPE[shape]
            structural = {"merge": "merge", "split": "split",
                          "jp_only": "drop", "en_only": "addition"}.get(rel)
            if structural and structural not in lib_types:
                probs.append(f"{w}: shape implies {structural!r} but no such "
                             f"liberty entry")
            for t in lib_types & {"merge", "split", "drop", "addition"}:
                if structural != t:
                    probs.append(f"{w}: liberty {t!r} doesn't match shape "
                                 f"jp={len(jps)}/en={len(ens)}")
        missing = {"merge", "split", "drop", "addition"} - types_seen
        if missing:
            probs.append(f"{where}: missing required liberty types: "
                         f"{sorted(missing)}")
    return probs


def generate_book(chain, theme: str, chapters: int = 2, paragraphs: int = 20,
                  intra_liberties: int = 2,
                  vocab: Optional[List[str]] = None) -> dict:
    """LLM loop: prompt -> parse -> validate -> repair (errors fed back).
    Returns the validated master source dict. chain: ChainClient-compatible."""
    vocab_clause = (VOCAB_CLAUSE.format(vocab="、".join(vocab))
                    if vocab else "")
    prompt = GENERATOR_TEMPLATE.format(theme=theme, chapters=chapters,
                                       paragraphs=paragraphs,
                                       intra=intra_liberties,
                                       vocab_clause=vocab_clause)
    text, _source = chain.generate_with_source(
        prompt, system=GENERATOR_SYSTEM, json_mode=True)
    for attempt in range(MAX_REPAIR_ATTEMPTS + 1):
        try:
            doc = extract_json(text)
            probs = validate_master(doc, min_chapters=chapters)
        except SchemaError as e:
            probs = [str(e)]
            doc = None
        if not probs:
            return doc
        if attempt == MAX_REPAIR_ATTEMPTS:
            raise ValueError("generation failed after repairs: "
                             + "; ".join(probs[:10]))
        repair = (prompt + "\n\nYour previous response was rejected:\n- "
                  + "\n- ".join(probs[:15])
                  + "\nRespond again with STRICT valid JSON fixing every issue.")
        text, _source = chain.generate_with_source(
            repair, system=GENERATOR_SYSTEM, json_mode=True)
