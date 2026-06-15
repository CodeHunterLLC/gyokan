"""Drive pwa/src/focus.js through node with a fake bundle (sandbox-runnable)."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOCUS = (ROOT / "pwa" / "src" / "focus.js").as_uri()


def _node(script: str) -> str:
    res = subprocess.run(["node", "--input-type=module", "-e", script],
                         capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert res.returncode == 0, res.stderr
    return res.stdout.strip()


FAKE_BUNDLE = """
const paragraphs = {
  10: { id: 10, text: "日が沈んだ。" },
  11: { id: 11, text: "空は少しずつ暗くなった。" },
  20: { id: 20, text: "The sun set, and little by little the sky grew dark." },
};
const bundle = {
  alignmentForParagraph(id) {
    if (![10, 11, 20].includes(id)) return [];
    return [
      { id: 1, jp_paragraph_id: 10, en_paragraph_id: 20, confidence: 0.71,
        relation: "merge", group_id: 42 },
      { id: 2, jp_paragraph_id: 11, en_paragraph_id: 20, confidence: 0.71,
        relation: "merge", group_id: 42 },
    ];
  },
  paragraphById(id) { return paragraphs[id] ?? null; },
  analysisForGroup(gid) {
    if (gid !== 42) return null;
    return {
      translation_notes: [{ type: "merge", note: "two JP merged" }],
      grammar_highlights: [
        { char_start: 7, char_end: 12, pattern: "少しずつ+なる",
          explanation: "gradual change." },
      ],
      nuance_flags: [],
      analysis_source: "mock",
    };
  },
};
"""


def test_focus_data_merge_group():
    script = f"""
import {{ focusDataForParagraph }} from {json.dumps(FOCUS)};
{FAKE_BUNDLE}
const d = focusDataForParagraph(bundle, 10);
console.log(JSON.stringify({{
  rel: d.relation, lib: d.liberties, jp: d.jpTexts, en: d.enTexts,
  notes: d.analysis.translation_notes.length }}));
"""
    out = json.loads(_node(script))
    assert out["rel"] == "merge"
    assert out["lib"] is True            # non-1to1 => liberties badge
    assert out["jp"] == ["日が沈んだ。", "空は少しずつ暗くなった。"]
    assert out["en"] == ["The sun set, and little by little the sky grew dark."]
    assert out["notes"] == 1


def test_highlight_for_token_offset_in_merged_group():
    # Token 暗く in the SECOND paragraph of the merge: paragraph offset is
    # len("日が沈んだ。")+1 = 7; token char range 5..7 within its paragraph
    # -> group span 12..14, which does NOT hit the highlight [7,12).
    # Token 少しずつ at 3..7 -> group span 10..14? no: 3+7=10..11+... check hit.
    script = f"""
import {{ highlightForToken }} from {json.dumps(FOCUS)};
{FAKE_BUNDLE}
const hit = highlightForToken(bundle, 11, {{ char_start: 2, char_end: 6 }});
const miss = highlightForToken(bundle, 11, {{ char_start: 8, char_end: 10 }});
console.log(JSON.stringify({{ hit: hit ? hit.pattern : null,
                              miss: miss ? miss.pattern : null }}));
"""
    out = json.loads(_node(script))
    assert out["hit"] == "少しずつ+なる"
    assert out["miss"] is None


def test_liberty_badge_threshold():
    script = f"""
import {{ focusDataForParagraph }} from {json.dumps(FOCUS)};
const mk = (conf, rel) => ({{
  alignmentForParagraph: () => [{{ id: 1, jp_paragraph_id: 1,
    en_paragraph_id: 2, confidence: conf, relation: rel, group_id: 1 }}],
  paragraphById: (id) => ({{ id, text: "x" }}),
  analysisForGroup: () => null,
}});
console.log(JSON.stringify([
  focusDataForParagraph(mk(0.9, "1to1"), 1).liberties,
  focusDataForParagraph(mk(0.3, "1to1"), 1).liberties,
  focusDataForParagraph(mk(0.9, "split"), 1).liberties,
]));
"""
    assert json.loads(_node(script)) == [False, True, True]
