#!/usr/bin/env python3
"""Build the two-sentence micro test EPUB pair (testdata/micro/).

Outputs:
  book_jp.epub / book_en.epub  — valid EPUB3, one chapter, two paragraphs
  jp.json / en.json            — paragraph ground truth
  alignment_truth.json         — 1:1 alignment map

  python scripts/build_micro_book.py
"""
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from parallel_reader.synthbook import derive_artifacts  # noqa: E402

MICRO = ROOT / "testdata" / "micro"


def main():
    src = yaml.safe_load((MICRO / "source.yaml").read_text(encoding="utf-8"))
    stats = derive_artifacts(src, MICRO, identifier_prefix="urn:micro")
    print(f"OK: {stats['jp_paragraphs']} JP / {stats['en_paragraphs']} EN paragraphs")
    print(f"     {MICRO / 'book_jp.epub'}")
    print(f"     {MICRO / 'book_en.epub'}")
    truth = json.loads((MICRO / "alignment_truth.json").read_text("utf-8"))
    for i, row in enumerate(truth):
        print(f"  [{i}] 1:1 — {row['jp']} jp / {row['en']} en")


if __name__ == "__main__":
    main()
