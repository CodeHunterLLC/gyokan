"""Reader view-options logic via node: sentence split/pairing, pagination,
viewPrefs persistence, and granularity unit building (pure JS, node-driven)."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "pwa" / "src"


def _run(script):
    res = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=str(SRC))
    assert res.returncode == 0, res.stderr
    return res.stdout.strip()


def _uri(rel):
    return (SRC / rel).as_uri()


def test_sentence_split_jp_en():
    out = json.loads(_run(f"""
import {{ splitTextIntoSentences }} from {json.dumps(_uri('reader/sentences.js'))};
console.log(JSON.stringify({{
  en: splitTextIntoSentences("The sun set. A new day began.", "en"),
  enq: splitTextIntoSentences("“Really?” she asked. He nodded.", "en"),
  jp: splitTextIntoSentences("星を見た。空が暗い。", "jp"),
  jpDlg: splitTextIntoSentences("「おはよう！」と言った。", "jp"),
  jpTwo: splitTextIntoSentences("「すごい！」「本当に？」", "jp"),
}}));
"""))
    assert out["en"] == ["The sun set.", "A new day began."]
    assert out["enq"] == ["“Really?” she asked.", "He nodded."]
    assert out["jp"] == ["星を見た。", "空が暗い。"]
    assert out["jpDlg"] == ["「おはよう！」と言った。"]          # dialogue not over-split
    assert out["jpTwo"] == ["「すごい！」", "「本当に？」"]


def test_pairing_confidence():
    out = json.loads(_run(f"""
import {{ pairSentences, confidenceLevel }} from {json.dumps(_uri('reader/sentences.js'))};
const hi = pairSentences(["a","b"], ["A","B"], {{groupConfidence:0.9, relation:"1to1"}});
const sk = pairSentences(["a","b","c"], ["A","B"], {{groupConfidence:0.9, relation:"split"}});
console.log(JSON.stringify({{
  levels: [confidenceLevel(0.9), confidenceLevel(0.5), confidenceLevel(0.2)],
  hiLevel: hi[0].level, hiSuggest: hi[0].suggestion,
  skLen: sk.length, leftoverEn: sk[2].en, leftoverHasSuggest: !!sk[2].suggestion,
  skLowered: sk[0].confidence < 0.9,
}}));
"""))
    assert out["levels"] == ["high", "medium", "low"]
    assert out["hiLevel"] == "high" and out["hiSuggest"] is None
    assert out["skLen"] == 3 and out["leftoverEn"] is None
    assert out["leftoverHasSuggest"] and out["skLowered"]


def test_pagination_packing():
    out = json.loads(_run(f"""
import {{ packIntoPages, clampPage, parseJumpTo, pageOfUnit }} from {json.dumps(_uri('reader/pagination.js'))};
console.log(JSON.stringify({{
  basic: packIntoPages([100,100,100], 250, 0),
  gap: packIntoPages([100,100,100], 250, 20),
  oversized: packIntoPages([300,100], 250, 0),
  empty: packIntoPages([], 250),
  page: pageOfUnit([[0,1],[2]], 2),
  clamp: [clampPage(-3,5), clampPage(9,5)],
  jump: [parseJumpTo("3",5), parseJumpTo("x",5)],
}}));
"""))
    assert out["basic"] == [[0, 1], [2]]
    assert out["gap"] == [[0, 1], [2]]
    assert out["oversized"] == [[0], [1]]
    assert out["empty"] == []
    assert out["page"] == 1
    assert out["clamp"] == [0, 4]
    assert out["jump"] == [2, None]


def test_view_prefs_persist():
    out = json.loads(_run(f"""
const store={{}};
globalThis.localStorage={{getItem:k=>k in store?store[k]:null,
  setItem:(k,v)=>{{store[k]=String(v)}},removeItem:k=>{{delete store[k]}}}};
const vp = await import({json.dumps(_uri('viewPrefs.js'))});
const d = vp.getViewPrefs();
vp.setViewPref(vp.KEYS.granularity, "sentence");
vp.setViewPref(vp.KEYS.flipped, true);
vp.setViewPref(vp.KEYS.layout, "jp");
const after = vp.getViewPrefs();
store["pr-reader-layout"]="bogus";
console.log(JSON.stringify({{
  defaults: [d.layout, d.granularity, d.flipped],
  after: [after.granularity, after.flipped, after.layout],
  swap: vp.swapSingleLanguage("jp"),
  fallback: vp.getViewPrefs().layout,
}}));
"""))
    assert out["defaults"] == ["parallel", "paragraph", False]
    assert out["after"] == ["sentence", True, "jp"]
    assert out["swap"] == "en"
    assert out["fallback"] == "parallel"


def test_reading_units_granularity():
    out = json.loads(_run(f"""
import {{ readingUnitsForChapter, unitJpText, unitEnText }} from {json.dumps(_uri('alignedBlocks.js'))};
const jpTokens=[{{surface:"星"}},{{surface:"を"}},{{surface:"見"}},{{surface:"た"}},{{surface:"。"}},
  {{surface:"空"}},{{surface:"が"}},{{surface:"暗い"}},{{surface:"。"}}];
const paras={{1:{{id:1,idx:0,lang:"jp",text:"星を見た。空が暗い。"}},
  2:{{id:2,idx:0,lang:"en",text:"I looked at the stars. The sky was dark."}}}};
const bundle={{
  paragraphs:(ch,lang)=> lang==="jp"?[paras[1]]:[paras[2]],
  alignmentForParagraph:(id)=> (id===1||id===2)?[{{jp_paragraph_id:1,en_paragraph_id:2,relation:"1to1",confidence:0.9,group_id:1}}]:[],
  alignmentsForChapter:()=>[{{jp_paragraph_id:1,en_paragraph_id:2,relation:"1to1",confidence:0.9,group_id:1}}],
  paragraphById:(id)=>paras[id]||null,
  tokens:(id)=> id===1?jpTokens:[],
}};
const para = readingUnitsForChapter(bundle, 9, "paragraph");
const sent = readingUnitsForChapter(bundle, 9, "sentence");
console.log(JSON.stringify({{
  paraLen: para.length, paraKind: para[0].kind,
  paraJp: unitJpText(para[0]), paraEn: unitEnText(para[0]),
  sentLen: sent.length, sentKind: sent[0].kind,
  s0jp: unitJpText(sent[0]), s0en: unitEnText(sent[0]),
  s1jp: unitJpText(sent[1]), s1en: unitEnText(sent[1]),
  s0level: sent[0].pair.level,
}}));
"""))
    assert out["paraLen"] == 1 and out["paraKind"] == "paragraph"
    assert out["paraJp"] == "星を見た。空が暗い。"
    assert out["paraEn"] == "I looked at the stars. The sky was dark."
    assert out["sentLen"] == 2 and out["sentKind"] == "sentence"
    assert out["s0jp"] == "星を見た。" and out["s0en"] == "I looked at the stars."
    assert out["s1jp"] == "空が暗い。" and out["s1en"] == "The sky was dark."
    assert out["s0level"] == "high"
