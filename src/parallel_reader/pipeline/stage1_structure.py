"""Stage 1 — structure extraction (SPEC §4): EPUBs → chapter/paragraph rows.

Preserves original paragraph HTML and <ruby> furigana ground truth
(ruby_annotation table; Stage 2 readings are overridden by these spans).
Chapters are paired by index; a count mismatch is recorded, extra chapters of
either book are still stored (paired with NULL titles on the other side).
"""
from __future__ import annotations

from ..bundle import Bundle
from ..epub.reader import parse_epub


def run(bundle: Bundle, cfg) -> str:
    jp = parse_epub(cfg.jp_epub)
    en = parse_epub(cfg.en_epub)
    db = bundle.db
    with db:
        # clear own output (idempotent rerun); children first
        db.execute("DELETE FROM ruby_annotation")
        db.execute("DELETE FROM token")
        db.execute("DELETE FROM alignment")
        db.execute("DELETE FROM analysis")
        db.execute("DELETE FROM paragraph")
        db.execute("DELETE FROM chapter")
        db.execute("DELETE FROM book")
        db.execute(
            "INSERT INTO book(id,title_jp,title_en,manifest_json) VALUES(1,?,?,NULL)",
            (cfg.title_jp or jp.title, cfg.title_en or en.title))
        n_ch = max(len(jp.chapters), len(en.chapters))
        n_para = 0
        for ci in range(n_ch):
            jch = jp.chapters[ci] if ci < len(jp.chapters) else None
            ech = en.chapters[ci] if ci < len(en.chapters) else None
            cur = db.execute(
                "INSERT INTO chapter(book_id,idx,title_jp,title_en) VALUES(1,?,?,?)",
                (ci, jch.title if jch else None, ech.title if ech else None))
            chapter_id = cur.lastrowid
            for lang, ch in (("jp", jch), ("en", ech)):
                if ch is None:
                    continue
                for pi, p in enumerate(ch.paragraphs):
                    pc = db.execute(
                        "INSERT INTO paragraph(chapter_id,idx,lang,text,html_original)"
                        " VALUES(?,?,?,?,?)",
                        (chapter_id, pi, lang, p.text, p.html_original))
                    n_para += 1
                    if lang == "jp":
                        for r in p.ruby:
                            db.execute(
                                "INSERT INTO ruby_annotation"
                                "(paragraph_id,base,reading,char_start,char_end)"
                                " VALUES(?,?,?,?,?)",
                                (pc.lastrowid, r.base, r.reading,
                                 r.char_start, r.char_end))
    mismatch = "" if len(jp.chapters) == len(en.chapters) else \
        f" CHAPTER COUNT MISMATCH jp={len(jp.chapters)} en={len(en.chapters)}"
    return f"{n_ch} chapters, {n_para} paragraphs{mismatch}"
