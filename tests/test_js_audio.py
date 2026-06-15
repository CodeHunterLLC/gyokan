"""pwa/src/audio/segments.js via node — pure karaoke/segment logic."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEG = (ROOT / "pwa" / "src" / "audio" / "segments.js").as_uri()


def _node(script):
    res = subprocess.run(["node", "--input-type=module", "-e", script],
                         capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


SEGMENTS = [
    {"id": 1, "paragraph_id": 10, "lang": "en", "source": "m4b",
     "file_ref": "en/book.m4a", "start_ms": 0, "end_ms": 2000},
    {"id": 2, "paragraph_id": 11, "lang": "en", "source": "m4b",
     "file_ref": "en/book.m4a", "start_ms": 2000, "end_ms": 4500},
    {"id": 3, "paragraph_id": 20, "lang": "jp", "source": "tts",
     "file_ref": "jp/p20.wav", "start_ms": 0, "end_ms": 1500},
    {"id": 4, "paragraph_id": 21, "lang": "jp", "source": "tts",
     "file_ref": "jp/p21.wav", "start_ms": 0, "end_ms": 1800},
]


def test_word_index_binary_search():
    out = _node(f"""
import {{ wordIndexAt }} from {json.dumps(SEG)};
const words = [["an",0,300],["april",300,800],["morning",800,1400]];
console.log(JSON.stringify([
  wordIndexAt(words, 0), wordIndexAt(words, 299), wordIndexAt(words, 300),
  wordIndexAt(words, 1399), wordIndexAt(words, 1400), wordIndexAt(words, -5),
  wordIndexAt([], 100), wordIndexAt(null, 100),
]));""")
    assert out == [0, 0, 1, 2, -1, -1, -1, -1]


def test_paragraph_at_and_next_segment():
    out = _node(f"""
import {{ paragraphAt, nextSegment, segmentFor }} from {json.dumps(SEG)};
const segs = {json.dumps(SEGMENTS)};
const en = segs.filter((s) => s.lang === "en");
console.log(JSON.stringify([
  paragraphAt(en, 100), paragraphAt(en, 2000), paragraphAt(en, 9999),
  nextSegment(segs, segs[0])?.paragraph_id ?? null,
  nextSegment(segs, segs[1])?.paragraph_id ?? null,
  nextSegment(segs, segs[2])?.paragraph_id ?? null,
  segmentFor(segs, 21, "jp")?.id ?? null,
]));""")
    assert out == [10, 11, None, 11, None, 21, 4]


def test_counterpart_segment_language_toggle():
    out = _node(f"""
import {{ counterpartSegment }} from {json.dumps(SEG)};
const segs = {json.dumps(SEGMENTS)};
const align = [{{ jp_paragraph_id: 20, en_paragraph_id: 10,
                  relation: "1to1", group_id: 1 }}];
const a = counterpartSegment(align, segs, 20, "en");
const b = counterpartSegment(align, segs, 10, "jp");
const c = counterpartSegment([], segs, 20, "en");
console.log(JSON.stringify([a?.paragraph_id ?? null,
                            b?.paragraph_id ?? null, c]));""")
    assert out == [10, 20, None]
