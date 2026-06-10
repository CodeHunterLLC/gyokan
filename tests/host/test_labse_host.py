"""LaBSE alignment quality — activates after `pip install sentence-transformers`
(first run downloads ~1.8 GB). Must beat the fixture embedder's bar."""
import json
from pathlib import Path

import pytest

pytest.importorskip("sentence_transformers")

from parallel_reader.pipeline.runner import PipelineConfig  # noqa: E402
from parallel_reader.pipeline.runner import compile as run_compile  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
SYN = ROOT / "testdata" / "synthetic"


def test_labse_alignment_meets_thresholds(tmp_path):
    cfg = PipelineConfig(
        jp_epub=SYN / "book_jp.epub", en_epub=SYN / "book_en.epub",
        bundle_path=tmp_path / "labse.sqlite", tokenizer="fixture",
        lexicon_path=SYN / "lexicon.json", jmdict_path=SYN / "mini_jmdict.xml",
        embedder="labse", analysis=False)
    b = run_compile(cfg, log=lambda s: None)
    b.close()
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "alignment_eval", ROOT / "evals" / "alignment_eval.py")
    ev = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ev)
    from parallel_reader.bundle import Bundle
    truth = json.loads((SYN / "alignment_truth.json").read_text("utf-8"))
    with Bundle(tmp_path / "labse.sqlite") as b:
        got = ev.load_groups(b)
    tkeys = {(t["chapter"], tuple(t["jp"]), tuple(t["en"])): t["relation"]
             for t in truth}
    acc = sum(1 for k, rel in tkeys.items()
              if k in got and got[k][0] == rel) / len(tkeys)
    assert acc >= 0.90, f"LaBSE accuracy {acc:.1%} below fixture-embedder bar"
    gaps = [k for k, rel in tkeys.items() if rel in ("jp_only", "en_only")]
    assert all(k in got and got[k][0] == tkeys[k] for k in gaps), \
        "LaBSE failed to detect drops/additions"
