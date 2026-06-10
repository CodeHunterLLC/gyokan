#!/usr/bin/env python3
"""Alignment eval against synthetic ground truth (SPEC §8).

Reports:
- relation/group accuracy vs alignment_truth.json
- whether confidence correlates with planted liberties (clean 1to1 pairs should
  outscore liberty-flagged pairs; drops/additions must come out as gap groups)
Exit code 1 if below thresholds (used as a test).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from parallel_reader.bundle import Bundle  # noqa: E402

SYN = ROOT / "testdata" / "synthetic"


def load_groups(bundle: Bundle):
    """bundle alignment rows -> {(chapter_idx, (jp_idx...), (en_idx...)): (relation, conf)}"""
    rows = bundle.db.execute("""
        SELECT a.group_id, a.relation, a.confidence,
               cj.idx AS jp_ch, pj.idx AS jp_idx, ce.idx AS en_ch, pe.idx AS en_idx
        FROM alignment a
        LEFT JOIN paragraph pj ON pj.id = a.jp_paragraph_id
        LEFT JOIN chapter cj ON cj.id = pj.chapter_id
        LEFT JOIN paragraph pe ON pe.id = a.en_paragraph_id
        LEFT JOIN chapter ce ON ce.id = pe.chapter_id
        ORDER BY a.group_id""").fetchall()
    groups = {}
    for r in rows:
        g = groups.setdefault(r["group_id"],
                              {"jp": set(), "en": set(), "ch": None,
                               "relation": r["relation"], "conf": r["confidence"]})
        if r["jp_idx"] is not None:
            g["jp"].add(r["jp_idx"])
            g["ch"] = r["jp_ch"]
        if r["en_idx"] is not None:
            g["en"].add(r["en_idx"])
            g["ch"] = g["ch"] if g["ch"] is not None else r["en_ch"]
    return {(g["ch"], tuple(sorted(g["jp"])), tuple(sorted(g["en"]))):
            (g["relation"], g["conf"]) for g in groups.values()}


def main(bundle_path):
    truth = json.loads((SYN / "alignment_truth.json").read_text(encoding="utf-8"))
    libs = json.loads((SYN / "liberty_log.json").read_text(encoding="utf-8"))
    with Bundle(bundle_path) as b:
        got = load_groups(b)

    truth_keys = {(t["chapter"], tuple(t["jp"]), tuple(t["en"])): t["relation"]
                  for t in truth}
    hit = sum(1 for k, rel in truth_keys.items()
              if k in got and got[k][0] == rel)
    acc = hit / len(truth_keys)

    lib_keys = {(l["chapter"], tuple(l["jp"]), tuple(l["en"]))
                for l in libs if l["type"] in
                ("localization", "register_shift", "softening", "intensification")}
    clean_conf = [v[1] for k, v in got.items()
                  if v[0] == "1to1" and k in truth_keys and k not in lib_keys]
    lib_conf = [got[k][1] for k in lib_keys if k in got]
    mean = lambda xs: sum(xs) / len(xs) if xs else float("nan")

    gap_truth = {k for k, rel in truth_keys.items() if rel in ("jp_only", "en_only")}
    gap_hit = sum(1 for k in gap_truth if k in got and got[k][0] == truth_keys[k])

    print(f"group+relation accuracy : {hit}/{len(truth_keys)} = {acc:.1%}")
    print(f"drops/additions found   : {gap_hit}/{len(gap_truth)}")
    print(f"mean confidence  clean 1to1     : {mean(clean_conf):.3f}  (n={len(clean_conf)})")
    print(f"mean confidence  liberty 1to1   : {mean(lib_conf):.3f}  (n={len(lib_conf)})")
    correlated = mean(lib_conf) < mean(clean_conf)
    print(f"confidence correlates with liberties: {'YES' if correlated else 'NO'}")
    ok = acc >= 0.85 and gap_hit == len(gap_truth) and correlated
    print("PASS" if ok else "FAIL (thresholds: acc>=85%, all gaps found, correlation)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/syn.sqlite"))
