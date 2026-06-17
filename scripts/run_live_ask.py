#!/usr/bin/env python3
"""HOST SCRIPT — live /ask verification with Gemini (cloud chain).

  python scripts/run_live_ask.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

from fastapi.testclient import TestClient  # noqa: E402

from parallel_reader.api.app import create_app  # noqa: E402
from parallel_reader.pipeline.runner import PipelineConfig, compile  # noqa: E402

SYN = ROOT / "testdata" / "synthetic"


def main():
    work = ROOT / "out" / "live_ask"
    work.mkdir(parents=True, exist_ok=True)
    bundle_path = work / "synthetic.sqlite"
    srs_path = work / "srs.sqlite"
    cfg = PipelineConfig(
        jp_epub=SYN / "book_jp.epub", en_epub=SYN / "book_en.epub",
        bundle_path=bundle_path, tokenizer="fixture",
        lexicon_path=SYN / "lexicon.json",
        jmdict_path=SYN / "mini_jmdict.xml", embedder="lexicon",
        analysis=False)
    compile(cfg, log=lambda s: None).close()
    app = create_app(bundles_dir=work, srs_db=srs_path)
    with TestClient(app) as client:
        import sqlite3
        db = sqlite3.connect(str(bundle_path))
        pid = db.execute(
            "SELECT MIN(id) FROM paragraph WHERE lang='jp'").fetchone()[0]
        db.close()
        body = {"bundle_id": "synthetic", "scope_type": "paragraph",
                "scope_id": pid, "question": "What nuance does this carry?",
                "prefer": "cloud"}
        r1 = client.post("/ask", json=body).json()
        print("first:", {k: r1[k] for k in ("cached", "model") if k in r1})
        assert r1.get("cached") is False, r1
        assert r1.get("answer"), "empty answer"
        assert str(r1.get("model", "")).startswith("gemini"), r1
        r2 = client.post("/ask", json=body).json()
        print("second:", {k: r2[k] for k in ("cached", "model") if k in r2})
        assert r2.get("cached") is True, r2
        assert r2.get("answer") == r1.get("answer")
    print("PASS: live /ask via Gemini with cache hit")


if __name__ == "__main__":
    main()
