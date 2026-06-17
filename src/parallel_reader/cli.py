"""CLI for the book compiler (SPEC §4): python -m parallel_reader <cmd>."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .bundle import Bundle
from .pipeline.runner import PipelineConfig, compile as compile_pipeline


def cmd_compile(args) -> int:
    tts_langs = tuple(x.strip() for x in args.tts_langs.split(",") if x.strip())
    cfg = PipelineConfig(
        jp_epub=Path(args.jp), en_epub=Path(args.en),
        bundle_path=Path(args.output),
        tokenizer=args.tokenizer,
        lexicon_path=Path(args.lexicon) if args.lexicon else None,
        jmdict_path=Path(args.jmdict) if args.jmdict else None,
        embedder=args.embedder,
        analysis=not args.no_analysis,
        audio=args.audio,
        en_audiobook=Path(args.en_audiobook) if args.en_audiobook else None,
        aligner=args.aligner, tts_engine=args.tts_engine,
        en_tts_engine=args.en_tts_engine,
        en_tts_voice=args.en_tts_voice,
        tts_voice=args.tts_voice,
        tts_langs=tts_langs,
        force_stages=args.force or [],
    )
    bundle = compile_pipeline(cfg)
    print(f"bundle written: {cfg.bundle_path}")
    bundle.close()
    return 0


def cmd_inspect(args) -> int:
    b = Bundle(args.bundle)
    m = b.manifest()
    print(json.dumps(m, indent=2, ensure_ascii=False) if m else "no manifest")
    for r in b.db.execute(
            "SELECT relation, COUNT(DISTINCT group_id) n, AVG(confidence) avg_conf"
            " FROM alignment GROUP BY relation"):
        print(f"  {r['relation']:8s} groups={r['n']:4d} avg_conf={r['avg_conf']:.3f}")
    b.close()
    return 0


def cmd_dump_alignments(args) -> int:
    b = Bundle(args.bundle)
    rows = b.db.execute("""
        SELECT a.group_id, a.relation, a.confidence,
               jp.text AS jp_text, en.text AS en_text
        FROM alignment a
        LEFT JOIN paragraph jp ON jp.id = a.jp_paragraph_id
        LEFT JOIN paragraph en ON en.id = a.en_paragraph_id
        ORDER BY a.group_id, a.id""").fetchall()
    for r in rows:
        print(f"[g{r['group_id']:03d} {r['relation']:7s} {r['confidence']:.2f}] "
              f"JP: {(r['jp_text'] or '—')[:42]} | EN: {(r['en_text'] or '—')[:48]}")
    b.close()
    return 0


def cmd_inspect_epub(args) -> int:
    """Triage a new EPUB before compiling (real-book intake)."""
    import re
    from .epub.reader import parse_epub
    book = parse_epub(args.epub)
    kana = re.compile(r"[ぁ-んァ-ヶ]")
    sample = " ".join(p.text for ch in book.chapters
                      for p in ch.paragraphs[:5])[:3000]
    ratio = len(kana.findall(sample)) / max(1, len(sample))
    n_para = sum(len(c.paragraphs) for c in book.chapters)
    n_ruby = sum(len(p.ruby) for c in book.chapters for p in c.paragraphs)
    print(f"title      : {book.title}")
    print(f"declared   : lang={book.language!r} id={book.identifier!r}")
    print(f"detected   : {'jp' if ratio > 0.1 else 'en'} "
          f"(kana ratio {ratio:.2f})")
    print(f"chapters   : {len(book.chapters)}")
    print(f"paragraphs : {n_para}")
    print(f"ruby       : {n_ruby} annotations "
          f"({'ground-truth furigana available' if n_ruby else 'none — readings will be generated'})")
    for i, ch in enumerate(book.chapters[:12]):
        first = ch.paragraphs[0].text[:44] if ch.paragraphs else ""
        print(f"  [{i}] {ch.title[:30]:32s} {len(ch.paragraphs):4d} ¶  {first}")
    if len(book.chapters) > 12:
        print(f"  … {len(book.chapters) - 12} more")
    if n_para == 0:
        print("WARNING: no paragraphs extracted — open an issue with this file")
        return 1
    return 0


def cmd_doctor(args) -> int:
    """Bundle integrity check: schema, counts, checksums, orphans, offsets."""
    import json as _json
    b = Bundle(args.bundle)
    db = b.db
    problems = []

    def q(sql):
        return db.execute(sql).fetchone()[0]

    m = b.manifest()
    if not m:
        problems.append("no manifest (finalize stage never ran)")
    else:
        from .pipeline.finalize import _table_checksum
        for table, cols in (
                ("paragraph", "id,chapter_id,idx,lang,text"),
                ("token", "id,paragraph_id,idx,surface"),
                ("alignment", "id,jp_paragraph_id,en_paragraph_id,relation,group_id")):
            want = m.get("checksums", {}).get(table)
            got = _table_checksum(db, table, cols)
            if want and want != got:
                problems.append(f"checksum drift in {table}: "
                                f"manifest {want} != actual {got}")
        for tbl, n in m.get("counts", {}).items():
            actual = q(f"SELECT COUNT(*) FROM {tbl}")
            if actual != n:
                problems.append(f"count drift {tbl}: manifest {n} != {actual}")
    orphans = q("SELECT COUNT(*) FROM token t LEFT JOIN paragraph p "
                "ON p.id=t.paragraph_id WHERE p.id IS NULL")
    if orphans:
        problems.append(f"{orphans} orphan tokens")
    bad_align = q("SELECT COUNT(*) FROM alignment WHERE jp_paragraph_id IS NULL "
                  "AND en_paragraph_id IS NULL")
    if bad_align:
        problems.append(f"{bad_align} alignment rows with no paragraphs")
    bad_off = q("SELECT COUNT(*) FROM token t JOIN paragraph p "
                "ON p.id=t.paragraph_id WHERE t.char_end > LENGTH(p.text) "
                "OR t.char_start < 0 OR t.char_start >= t.char_end")
    if bad_off:
        problems.append(f"{bad_off} tokens with out-of-bounds offsets")
    n_jp = q("SELECT COUNT(*) FROM paragraph WHERE lang='jp'")
    aligned_jp = q("SELECT COUNT(DISTINCT jp_paragraph_id) FROM alignment "
                   "WHERE jp_paragraph_id IS NOT NULL")
    if n_jp and aligned_jp < n_jp:
        problems.append(f"alignment coverage: {aligned_jp}/{n_jp} JP paragraphs")
    n_groups = q("SELECT COUNT(DISTINCT group_id) FROM alignment")
    n_analysis = q("SELECT COUNT(*) FROM analysis")
    print(f"analysis coverage : {n_analysis}/{n_groups} groups"
          + ("" if n_analysis >= n_groups else "  (stage4 incomplete — informational)"))
    audio_dir = Path(str(Path(args.bundle)).removesuffix(".sqlite") + ".audio")
    missing_audio = 0
    for row in db.execute("SELECT DISTINCT file_ref FROM audio_segment"):
        if not (audio_dir / row["file_ref"]).exists():
            missing_audio += 1
    if missing_audio:
        problems.append(f"{missing_audio} audio_segment file_refs missing "
                        f"under {audio_dir}")
    for p in problems:
        print(f"PROBLEM: {p}")
    print("OK" if not problems else f"{len(problems)} problem(s)")
    b.close()
    return 1 if problems else 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="parallel_reader")
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("compile", help="compile a JP+EN EPUB pair into a bundle")
    c.add_argument("--jp", required=True)
    c.add_argument("--en", required=True)
    c.add_argument("-o", "--output", required=True)
    c.add_argument("--tokenizer", default="fixture", choices=["fixture", "fugashi"])
    c.add_argument("--lexicon")
    c.add_argument("--jmdict")
    c.add_argument("--embedder", default="lexicon", choices=["lexicon", "labse"])
    c.add_argument("--force", nargs="*", help="stage names to re-run")
    c.add_argument("--no-analysis", action="store_true",
                   help="skip the LLM analysis pass (stage4)")
    c.add_argument("--audio", action="store_true", help="run the audio pass")
    c.add_argument("--en-audiobook", help="EN audiobook (m4b/mp3) for alignment")
    c.add_argument("--aligner", default="stub", choices=["stub", "whisperx"])
    c.add_argument("--tts-engine", default="stub",
                   choices=["stub", "style-bert-vits2", "gpt-sovits", "xtts-v2"])
    c.add_argument("--en-tts-engine",
                   help="EN compile engine (default: xtts-v2 when JP engine is real)")
    c.add_argument("--en-tts-voice", default=None,
                   help="XTTS voice id under XTTS_VOICES_DIR (default: angie.F)")
    c.add_argument("--tts-voice", default="default")
    c.add_argument("--tts-langs", default="jp",
                   help="comma-separated langs for per-paragraph TTS: jp,en")
    c.set_defaults(fn=cmd_compile)

    i = sub.add_parser("inspect", help="print bundle manifest + alignment summary")
    i.add_argument("bundle")
    i.set_defaults(fn=cmd_inspect)

    d = sub.add_parser("dump-alignments", help="human-readable alignment dump")
    d.add_argument("bundle")
    d.set_defaults(fn=cmd_dump_alignments)

    e = sub.add_parser("inspect-epub", help="triage an EPUB before compiling")
    e.add_argument("epub")
    e.set_defaults(fn=cmd_inspect_epub)

    g = sub.add_parser("doctor", help="bundle integrity check")
    g.add_argument("bundle")
    g.set_defaults(fn=cmd_doctor)

    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
