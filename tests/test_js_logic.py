"""Drive the PWA's pure-JS logic through node — runnable in-sandbox.

Two purposes:
1. romaji parity: the JS port must agree with parallel_reader.romaji for every
   reading in the synthetic lexicon (plus edge cases).
2. paragraphRuns sanity on real token rows from a compiled bundle.
"""
import json
import subprocess
from pathlib import Path

from parallel_reader.romaji import kana_to_romaji

ROOT = Path(__file__).resolve().parent.parent
PWA = ROOT / "pwa" / "src"


def _node(script: str) -> str:
    res = subprocess.run(["node", "--input-type=module", "-e", script],
                         capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert res.returncode == 0, res.stderr
    return res.stdout


def test_romaji_js_python_parity():
    lex = json.loads((ROOT / "testdata/synthetic/lexicon.json").read_text("utf-8"))
    readings = sorted({e["reading"] for e in lex["entries"] if e["reading"]})
    readings += ["きょうしつ", "ちぇっくした", "ほんや", "しんぶん", "ぴーく",
                 "いっしょ", "ペルセウスざりゅうせいぐん"]
    script = f"""
import {{ kanaToRomaji }} from {json.dumps((PWA / 'romaji.js').as_uri())};
const readings = {json.dumps(readings, ensure_ascii=False)};
console.log(JSON.stringify(readings.map(kanaToRomaji)));
"""
    got = json.loads(_node(script))
    want = [kana_to_romaji(r) for r in readings]
    mismatches = [(r, g, w) for r, g, w in zip(readings, got, want) if g != w]
    assert not mismatches, mismatches[:5]


def test_paragraph_runs_on_real_tokens(tmp_path):
    from parallel_reader.pipeline.runner import PipelineConfig
    from parallel_reader.pipeline.runner import compile as run_compile
    syn = ROOT / "testdata" / "synthetic"
    cfg = PipelineConfig(
        jp_epub=syn / "book_jp.epub", en_epub=syn / "book_en.epub",
        bundle_path=tmp_path / "b.sqlite", tokenizer="fixture",
        lexicon_path=syn / "lexicon.json", jmdict_path=syn / "mini_jmdict.xml",
        embedder="lexicon", analysis=False)
    b = run_compile(cfg, log=lambda s: None)
    rows = b.db.execute(
        "SELECT surface, lemma, reading_kana, pos, conj_type, conj_form, jmdict_id"
        " FROM token WHERE paragraph_id=(SELECT MIN(id) FROM paragraph WHERE lang='jp')"
        " ORDER BY idx").fetchall()
    tokens = [dict(r) for r in rows]
    b.close()
    script = f"""
import {{ paragraphRuns }} from {json.dumps((PWA / 'script.js').as_uri())};
const tokens = {json.dumps(tokens, ensure_ascii=False)};
for (const mode of ["furigana", "kana", "romaji"]) {{
  const runs = paragraphRuns(tokens, mode, "all");
  if (runs.length !== tokens.length) throw new Error("run count " + mode);
}}
const furi = paragraphRuns(tokens, "furigana", "all");
const ruby = furi.filter((r) => r.type === "ruby");
if (ruby.length === 0) throw new Error("no ruby runs for kanji tokens");
if (!ruby.every((r) => r.reading && r.reading.length)) throw new Error("ruby w/o reading");
const none = paragraphRuns(tokens, "furigana", "none");
if (none.some((r) => r.type === "ruby")) throw new Error("density none leaked ruby");
console.log("OK " + ruby.length + " ruby runs");
"""
    out = _node(script)
    assert out.startswith("OK")
