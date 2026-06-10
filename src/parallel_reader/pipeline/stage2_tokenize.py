"""Stage 2 — tokenization & dictionary linking (SPEC §4). Deterministic, no LLM.

- Tokenizes every JP paragraph with the configured tokenizer.
- <ruby> ground truth from Stage 1 overrides generated readings (SPEC Stage 1).
- Links tokens to JMdict (longest-match expressions, then lemma) and stores the
  referenced JMdict entries in the bundle so lookup works offline.
"""
from __future__ import annotations

from ..bundle import Bundle
from ..jmdict import entry_rows, link_tokens, load_jmdict


def make_tokenizer(cfg):
    if cfg.tokenizer == "fixture":
        from ..tokenize.fixture import FixtureTokenizer
        if not cfg.lexicon_path:
            raise ValueError("fixture tokenizer requires lexicon_path")
        return FixtureTokenizer.from_json(cfg.lexicon_path)
    if cfg.tokenizer == "fugashi":
        from ..tokenize.fugashi_adapter import FugashiTokenizer
        return FugashiTokenizer()
    raise ValueError(f"unknown tokenizer {cfg.tokenizer!r}")


def run(bundle: Bundle, cfg) -> str:
    tok = make_tokenizer(cfg)
    jmdict = load_jmdict(cfg.jmdict_path) if cfg.jmdict_path else None
    db = bundle.db
    paragraphs = db.execute(
        "SELECT id, text FROM paragraph WHERE lang='jp' ORDER BY id").fetchall()
    n_tok = 0
    used_ids = set()
    with db:
        db.execute("DELETE FROM token")
        db.execute("DELETE FROM jmdict_entry")
        for para in paragraphs:
            ruby = db.execute(
                "SELECT base, reading, char_start, char_end FROM ruby_annotation"
                " WHERE paragraph_id=?", (para["id"],)).fetchall()
            tokens = tok.tokenize(para["text"])
            if jmdict is not None:
                link_tokens(tokens, jmdict)
            for i, t in enumerate(tokens):
                reading = t.reading_kana
                for r in ruby:  # ruby ground truth overrides generated reading
                    if r["char_start"] == t.char_start and r["char_end"] == t.char_end:
                        reading = r["reading"]
                        break
                db.execute(
                    "INSERT INTO token(paragraph_id,idx,surface,lemma,reading_kana,"
                    "pos,conj_type,conj_form,char_start,char_end,jmdict_id)"
                    " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (para["id"], i, t.surface, t.lemma, reading, t.pos,
                     t.conj_type, t.conj_form, t.char_start, t.char_end,
                     t.jmdict_id))
                if t.jmdict_id:
                    used_ids.add(t.jmdict_id)
                n_tok += 1
        if jmdict is not None:
            for row in entry_rows(jmdict):
                if row[0] in used_ids:
                    db.execute(
                        "INSERT OR REPLACE INTO jmdict_entry"
                        "(jmdict_id,kanji,reading,pos,glosses_json)"
                        " VALUES(?,?,?,?,?)", row)
    return f"{n_tok} tokens, {len(used_ids)} jmdict entries"
