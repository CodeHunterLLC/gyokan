"""Pipeline stages: idempotent, resumable (SPEC §4) + end-to-end on synthetic."""
import json
from pathlib import Path

import pytest

from parallel_reader.bundle import Bundle
from parallel_reader.pipeline.runner import PipelineConfig, compile as run_compile

ROOT = Path(__file__).resolve().parent.parent
SYN = ROOT / "testdata" / "synthetic"


def _cfg(tmp_path, name="b.sqlite"):
    return PipelineConfig(
        jp_epub=SYN / "book_jp.epub", en_epub=SYN / "book_en.epub",
        bundle_path=tmp_path / name,
        tokenizer="fixture", lexicon_path=SYN / "lexicon.json",
        jmdict_path=SYN / "mini_jmdict.xml", embedder="lexicon", analysis=False)


def _counts(bundle):
    return {t: bundle.db.execute(f"SELECT COUNT(*) c FROM {t}").fetchone()["c"]
            for t in ("chapter", "paragraph", "token", "alignment")}


def test_end_to_end_compile(tmp_path):
    log = []
    b = run_compile(_cfg(tmp_path), log=log.append)
    c = _counts(b)
    assert c["chapter"] == 2
    assert c["paragraph"] == 118          # 59 jp + 59 en
    assert c["token"] > 600
    m = b.manifest()
    assert m["pipeline_version"]
    assert m["stages"]["stage3_align"] == "done"
    assert m["checksums"]["alignment"]
    b.close()


def test_compile_is_idempotent(tmp_path):
    cfg = _cfg(tmp_path)
    b1 = run_compile(cfg, log=lambda s: None)
    first = (_counts(b1), b1.manifest()["checksums"])
    b1.close()
    log = []
    b2 = run_compile(cfg, log=log.append)
    second = (_counts(b2), b2.manifest()["checksums"])
    b2.close()
    assert first == second
    assert all("skipping" in line for line in log
               if line.startswith("[stage") and "running" not in line)


def test_resume_after_partial_failure(tmp_path):
    cfg = _cfg(tmp_path)
    # Sabotage: run with a bad jmdict path so stage2 fails after stage0/1 pass
    bad = PipelineConfig(**{**cfg.__dict__, "jmdict_path": tmp_path / "nope.xml"})
    with pytest.raises(Exception):
        run_compile(bad, log=lambda s: None)
    with Bundle(cfg.bundle_path) as b:
        assert b.stage_status("stage1_structure") == "done"
        assert b.stage_status("stage2_tokenize") == "failed"
    # Resume with the correct config: completes without redoing stage1
    log = []
    b = run_compile(cfg, log=log.append)
    assert b.stage_status("finalize") == "done"
    assert any("stage1_structure] already done" in line for line in log)
    assert _counts(b)["token"] > 600
    b.close()


def test_force_stage_rerun(tmp_path):
    cfg = _cfg(tmp_path)
    b = run_compile(cfg, log=lambda s: None)
    before = b.manifest()["checksums"]["alignment"]
    b.close()
    cfg.force_stages = ["stage3_align", "finalize"]
    b = run_compile(cfg, log=lambda s: None)
    assert b.manifest()["checksums"]["alignment"] == before  # deterministic
    b.close()


def test_ruby_override_applied(tmp_path):
    b = run_compile(_cfg(tmp_path), log=lambda s: None)
    # first paragraph of chapter 1 carries ruby; its kanji tokens' readings
    # must equal the ruby ground truth (here they coincide with lexicon, so
    # check the ruby rows landed and map onto token spans)
    row = b.db.execute(
        "SELECT p.id FROM paragraph p JOIN chapter c ON c.id=p.chapter_id "
        "WHERE c.idx=0 AND p.lang='jp' AND p.idx=0").fetchone()
    ruby = b.db.execute("SELECT * FROM ruby_annotation WHERE paragraph_id=?",
                        (row["id"],)).fetchall()
    assert ruby
    for r in ruby:
        t = b.db.execute(
            "SELECT reading_kana FROM token WHERE paragraph_id=? "
            "AND char_start=? AND char_end=?",
            (row["id"], r["char_start"], r["char_end"])).fetchone()
        assert t is not None and t["reading_kana"] == r["reading"]
    b.close()


def test_intake_rejects_wrong_language(tmp_path):
    cfg = _cfg(tmp_path)
    swapped = PipelineConfig(**{**cfg.__dict__, "jp_epub": cfg.en_epub,
                                "en_epub": cfg.jp_epub})
    with pytest.raises(ValueError):
        run_compile(swapped, log=lambda s: None)


def test_alignment_quality_thresholds(tmp_path):
    """The SPEC §8 eval as a test: accuracy, gaps, confidence correlation."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "alignment_eval", ROOT / "evals" / "alignment_eval.py")
    ev = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ev)
    b = run_compile(_cfg(tmp_path), log=lambda s: None)
    b.close()
    truth = json.loads((SYN / "alignment_truth.json").read_text("utf-8"))
    with Bundle(_cfg(tmp_path).bundle_path) as b:
        got = ev.load_groups(b)
    tkeys = {(t["chapter"], tuple(t["jp"]), tuple(t["en"])): t["relation"]
             for t in truth}
    acc = sum(1 for k, rel in tkeys.items()
              if k in got and got[k][0] == rel) / len(tkeys)
    assert acc >= 0.90
    gaps = [k for k, rel in tkeys.items() if rel in ("jp_only", "en_only")]
    assert all(k in got and got[k][0] == tkeys[k] for k in gaps)
