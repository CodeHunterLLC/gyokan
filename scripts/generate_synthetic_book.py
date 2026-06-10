#!/usr/bin/env python3
"""Generate a NEW synthetic test book via LLM (SPEC §8 / §11) — HOST script
(needs .env keys; falls back per SPEC §7). The full pipeline is mock-tested
in tests/test_synthbook.py; this CLI is the live entry point.

Examples (host):
  python3 scripts/generate_synthetic_book.py --theme "ghost-story school club" \
      --out testdata/generated/ghost01
  python3 scripts/generate_synthetic_book.py --theme "space colony bakery" \
      --chapters 3 --paragraphs 25 --constrain-to-lexicon \
      --out testdata/generated/bakery01

--constrain-to-lexicon limits JP vocabulary to the existing fixture lexicon so
the FixtureTokenizer (and ruby generation) work on the new book too; without
it, tokenize generated books with fugashi on the host.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

from parallel_reader.synthbook import derive_artifacts, generate_book  # noqa: E402

SYN = ROOT / "testdata" / "synthetic"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--theme", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--chapters", type=int, default=2)
    ap.add_argument("--paragraphs", type=int, default=20)
    ap.add_argument("--intra-liberties", type=int, default=2)
    ap.add_argument("--constrain-to-lexicon", action="store_true")
    args = ap.parse_args()

    from parallel_reader.llm.chain import build_analysis_chain
    chain = build_analysis_chain()

    vocab = None
    tokenizer = None
    if args.constrain_to_lexicon:
        from parallel_reader.tokenize.fixture import FixtureTokenizer
        lex = json.loads((SYN / "lexicon.json").read_text("utf-8"))
        vocab = sorted(e["surface"] for e in lex["entries"])
        tokenizer = FixtureTokenizer.from_json(SYN / "lexicon.json")

    src = generate_book(chain, theme=args.theme, chapters=args.chapters,
                        paragraphs=args.paragraphs,
                        intra_liberties=args.intra_liberties, vocab=vocab)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "source.json").write_text(
        json.dumps(src, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        stats = derive_artifacts(src, out, tokenizer=tokenizer,
                                 identifier_prefix=f"urn:synthetic:{out.name}")
    except ValueError as e:
        print(f"WARNING: {e}\nRe-deriving without lexicon coverage "
              f"(host: tokenize with fugashi instead).")
        stats = derive_artifacts(src, out, tokenizer=None,
                                 identifier_prefix=f"urn:synthetic:{out.name}")
    print(f"OK -> {out}: {stats}")
    print("Next: compile it —\n  PYTHONPATH=src python3 -m parallel_reader "
          f"compile --jp {out}/book_jp.epub --en {out}/book_en.epub "
          f"-o {out}/bundle.sqlite --tokenizer fugashi --embedder labse\n"
          "and eval —\n"
          f"  (alignment_truth.json / liberty_log.json are in {out}; "
          "point the evals there)")


if __name__ == "__main__":
    main()
