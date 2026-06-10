"""Stage 3 — paragraph alignment (SPEC §4): embeddings + monotonic DP."""
from __future__ import annotations

import json

from ..align import align_chapter
from ..bundle import Bundle


def make_embedder(cfg):
    if cfg.embedder == "lexicon":
        from ..embed.lexicon_embedder import LexiconEmbedder
        from ..jmdict import load_jmdict
        from ..tokenize.fixture import FixtureTokenizer
        if not (cfg.lexicon_path and cfg.jmdict_path):
            raise ValueError("lexicon embedder requires lexicon_path and jmdict_path")
        tok = FixtureTokenizer.from_json(cfg.lexicon_path)
        jm = load_jmdict(cfg.jmdict_path)
        return LexiconEmbedder(tok, {e.jmdict_id: e.glosses for e in jm.entries})
    if cfg.embedder == "labse":
        from ..embed.labse import LaBSEEmbedder
        return LaBSEEmbedder()
    raise ValueError(f"unknown embedder {cfg.embedder!r}")


def run(bundle: Bundle, cfg) -> str:
    emb = make_embedder(cfg)
    db = bundle.db
    chapters = db.execute("SELECT id FROM chapter ORDER BY idx").fetchall()
    n_groups = 0
    group_id = 0
    with db:
        db.execute("DELETE FROM alignment")
        for ch in chapters:
            jp = db.execute(
                "SELECT id, text FROM paragraph WHERE chapter_id=? AND lang='jp'"
                " ORDER BY idx", (ch["id"],)).fetchall()
            en = db.execute(
                "SELECT id, text FROM paragraph WHERE chapter_id=? AND lang='en'"
                " ORDER BY idx", (ch["id"],)).fetchall()
            if not jp and not en:
                continue
            jp_emb = emb.embed([r["text"] for r in jp], "jp")
            en_emb = emb.embed([r["text"] for r in en], "en")
            for g in align_chapter(jp_emb, en_emb):
                group_id += 1
                n_groups += 1
                pairs = [(jp[i]["id"], None) for i in g.jp] if not g.en else \
                        [(None, en[j]["id"]) for j in g.en] if not g.jp else \
                        [(jp[i]["id"], en[j]["id"]) for i in g.jp for j in g.en]
                for jp_id, en_id in pairs:
                    db.execute(
                        "INSERT INTO alignment(jp_paragraph_id,en_paragraph_id,"
                        "confidence,relation,group_id) VALUES(?,?,?,?,?)",
                        (jp_id, en_id, g.confidence, g.relation, group_id))
    detail = {"groups": n_groups, "embedder": emb.name}
    return json.dumps(detail)
