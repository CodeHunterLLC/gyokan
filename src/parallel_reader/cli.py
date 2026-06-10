"""CLI for the book compiler (SPEC §4): python -m parallel_reader <cmd>."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .bundle import Bundle
from .pipeline.runner import PipelineConfig, compile as compile_pipeline


def cmd_compile(args) -> int:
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
        tts_voice=args.tts_voice,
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
                   choices=["stub", "style-bert-vits2", "gpt-sovits"])
    c.add_argument("--tts-voice", default="default")
    c.set_defaults(fn=cmd_compile)

    i = sub.add_parser("inspect", help="print bundle manifest + alignment summary")
    i.add_argument("bundle")
    i.set_defaults(fn=cmd_inspect)

    d = sub.add_parser("dump-alignments", help="human-readable alignment dump")
    d.add_argument("bundle")
    d.set_defaults(fn=cmd_dump_alignments)

    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
