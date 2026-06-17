#!/usr/bin/env python3
"""Narrated terminal walkthrough of the micro book bundle."""
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUNDLE = ROOT / "bundles" / "micro.sqlite"


def say(title, body=""):
    print(f"\n{'='*60}\n  {title}\n{'='*60}")
    if body:
        print(body)


def main():
    if not BUNDLE.exists():
        print("Run: python scripts/run_micro_demo.py")
        sys.exit(1)

    say("STEP 1 — EPUB source (what you 'own')",
        "testdata/micro/book_jp.epub + book_en.epub\n"
        "  1. 星がきれいな夜だった。\n"
        "  2. 彼女は何も言わなかった。")

    db = sqlite3.connect(BUNDLE)
    db.row_factory = sqlite3.Row

    say("STEP 2 — Compiler ate the EPUBs → SQLite bundle",
        f"  {BUNDLE}\n"
        f"  tokenizer: fugashi (UniDic)  |  embedder: LaBSE")

    ch = db.execute("SELECT * FROM chapter").fetchone()
    print(f"  chapter: {ch['title_jp']} / {ch['title_en']}")

    say("STEP 3 — Paragraph pairs (JP + EN aligned)")
    rows = db.execute("""
        SELECT a.group_id, a.relation, a.confidence,
               pj.text jp, pe.text en
        FROM alignment a
        LEFT JOIN paragraph pj ON pj.id = a.jp_paragraph_id
        LEFT JOIN paragraph pe ON pe.id = a.en_paragraph_id
        ORDER BY a.group_id""").fetchall()
    for r in rows:
        print(f"\n  [{r['group_id']}] {r['relation']} (conf {r['confidence']:.2f})")
        print(f"    JP: {r['jp']}")
        print(f"    EN: {r['en']}")

    say("STEP 4 — Tap-to-define tokens (sentence 1)")
    p1 = db.execute(
        "SELECT id FROM paragraph WHERE lang='jp' ORDER BY idx LIMIT 1").fetchone()["id"]
    tokens = db.execute(
        "SELECT surface, reading_kana, pos, jmdict_id FROM token "
        "WHERE paragraph_id=? ORDER BY char_start", (p1,)).fetchall()
    for t in tokens:
        gloss = ""
        if t["jmdict_id"]:
            g = db.execute(
                "SELECT glosses_json FROM jmdict_entry WHERE jmdict_id=?",
                (t["jmdict_id"],)).fetchone()
            if g:
                gloss = json.loads(g["glosses_json"])[0]
        print(f"    {t['surface']:8s}  {t['reading_kana']:8s}  {t['pos']:12s}  → {gloss}")

    say("STEP 5 — PWA reader (browser)",
        "  Open http://127.0.0.1:8500\n"
        "  Library → Download 'micro' → Open → tap any word\n"
        "  Toggle script: JP only / EN / both")

    say("STEP 6 — Live /ask (optional)",
        "  Long-press paragraph → ask a question\n"
        "  First hit: Ollama qwen3:32b  |  repeat: cached=true")

    db.close()
    print("\n✓ Micro book pipeline complete — ready for interactive reading.\n")


if __name__ == "__main__":
    main()
