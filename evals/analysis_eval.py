#!/usr/bin/env python3
"""Analysis-pass eval (SPEC §8): coverage + schema validity of stored
commentary; with a LIVE model (non-mock analysis_source) also measures liberty
recall against the planted liberty log.

Usage: python3 evals/analysis_eval.py <bundle.sqlite>
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from parallel_reader.bundle import Bundle  # noqa: E402

SYN = ROOT / "testdata" / "synthetic"
LIBERTY_TO_NOTE = {"merge": "merge", "split": "split", "drop": "drop",
                   "addition": "addition", "localization": "localization",
                   "register_shift": "register_shift",
                   "softening": "softening", "intensification": "intensification"}


def main(bundle_path):
    with Bundle(bundle_path) as b:
        n_groups = b.db.execute(
            "SELECT COUNT(DISTINCT group_id) c FROM alignment").fetchone()["c"]
        rows = b.db.execute("SELECT * FROM analysis").fetchall()
        sources = {r["analysis_source"] for r in rows}
        valid = 0
        for r in rows:
            try:
                for col in ("translation_notes_json", "grammar_highlights_json",
                            "nuance_flags_json"):
                    json.loads(r[col])
                valid += 1
            except (ValueError, TypeError):
                pass
        print(f"analysis coverage : {len(rows)}/{n_groups} alignment groups")
        print(f"schema-valid rows : {valid}/{len(rows)}")
        print(f"sources           : {sorted(sources)}")
        ok = len(rows) == n_groups and valid == len(rows)

        live = sources and not all(s.startswith("mock") for s in sources)
        if live:
            libs = json.loads((SYN / "liberty_log.json").read_text("utf-8"))
            notes_by_group = {}
            grows = b.db.execute("""
                SELECT an.alignment_group_id gid, an.translation_notes_json n,
                       cj.idx ch,
                       GROUP_CONCAT(DISTINCT pj.idx) jp,
                       GROUP_CONCAT(DISTINCT pe.idx) en
                FROM analysis an
                JOIN alignment a ON a.group_id = an.alignment_group_id
                LEFT JOIN paragraph pj ON pj.id=a.jp_paragraph_id
                LEFT JOIN chapter cj ON cj.id=pj.chapter_id
                LEFT JOIN paragraph pe ON pe.id=a.en_paragraph_id
                GROUP BY an.alignment_group_id""").fetchall()
            def key(ch, jp, en):
                f = lambda s: tuple(sorted(int(x) for x in s.split(","))) if s else ()
                return (ch, f(jp), f(en))
            for r in grows:
                notes_by_group[key(r["ch"], r["jp"], r["en"])] = \
                    {n["type"] for n in json.loads(r["n"])}
            hits = total = 0
            for lib in libs:
                total += 1
                k = (lib["chapter"], tuple(lib["jp"]), tuple(lib["en"]))
                want = LIBERTY_TO_NOTE[lib["type"]]
                got = notes_by_group.get(k, set())
                if want in got or (want in ("softening", "intensification")
                                   and got & {"softening", "intensification",
                                              "register_shift", "other"}):
                    hits += 1
            print(f"liberty recall    : {hits}/{total} = {hits/total:.1%} (live model)")
        else:
            print("liberty recall    : skipped (mock analysis source)")
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/syn.sqlite"))
