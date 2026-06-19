"""pwa/src/mediaIndex.js pure helpers via node (feature off by default)."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MI = (ROOT / "pwa" / "src" / "mediaIndex.js").as_uri()


def _run(script):
    res = subprocess.run(["node", "--input-type=module", "-e", script],
                         capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_feature_off_by_default_then_on():
    out = _run(f"""
const store={{}};
globalThis.localStorage={{getItem:k=>k in store?store[k]:null,setItem:(k,v)=>{{store[k]=String(v)}},removeItem:k=>{{delete store[k]}}}};
const mi=await import({json.dumps(MI)});
const before=[mi.mediaIndexEnabled(), mi.mediaIndexBase()];
store["pr-media-index-url"]="http://localhost:8700/";
const after=[mi.mediaIndexEnabled(), mi.mediaIndexBase()];
const fetchOff=await mi.fetchSharedMedia();   // base set now, but fetch undefined in node -> caught -> null
console.log(JSON.stringify({{before, after}}));
""")
    assert out["before"] == [False, ""]                 # off by default
    assert out["after"] == [True, "http://localhost:8700"]  # trailing slash trimmed


def test_to_library_item_and_reader_usable():
    out = _run(f"""
const mi=await import({json.dumps(MI)});
const m={{id:"hoshimi",kind:"epub_pair",title_jp:"星見",title_en:"Hoshimi",has_audio:1,
  cover_ref:"c.jpg",source_paths:{{jp_epub:"/a"}},meta:{{counts:{{paragraph:118}},size_bytes:1234}}}};
const li=mi.toLibraryItem(m);
console.log(JSON.stringify({{
  li, usableBundle:mi.isReaderUsable({{kind:"bundle"}}),
  usablePair:mi.isReaderUsable({{kind:"epub_pair"}}),
  usableAudio:mi.isReaderUsable({{kind:"audiobook"}}),
  usableImg:mi.isReaderUsable({{kind:"image_character"}}),
}}));
""")
    li = out["li"]
    assert li["id"] == "hoshimi" and li["source"] == "shared"
    assert li["title_jp"] == "星見" and li["has_audio"] is True
    assert li["counts"] == {"paragraph": 118} and li["size_bytes"] == 1234
    assert out["usableBundle"] and out["usablePair"]
    assert not out["usableAudio"] and not out["usableImg"]


def test_fetch_returns_null_when_off():
    out = _run(f"""
globalThis.localStorage={{getItem:()=>null,setItem:()=>{{}},removeItem:()=>{{}}}};
const mi=await import({json.dumps(MI)});
const r=await mi.fetchSharedMedia();
const reg=await mi.registerSharedMedia({{id:"x"}});
console.log(JSON.stringify({{r, reg}}));
""")
    assert out["r"] is None and out["reg"] is None      # graceful no-op when off
