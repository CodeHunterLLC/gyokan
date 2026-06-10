import json
from pathlib import Path

from parallel_reader.bundle import Bundle
from parallel_reader.llm.chain import ChainClient
from parallel_reader.llm.mock import EchoAnalysisMock, QuotaAfterNMock, StaticMock
from parallel_reader.pipeline.runner import PipelineConfig
from parallel_reader.pipeline.runner import compile as run_compile

ROOT = Path(__file__).resolve().parent.parent
SYN = ROOT / "testdata" / "synthetic"


def _cfg(tmp_path, chain, name="b.sqlite"):
    return PipelineConfig(
        jp_epub=SYN / "book_jp.epub", en_epub=SYN / "book_en.epub",
        bundle_path=tmp_path / name, tokenizer="fixture",
        lexicon_path=SYN / "lexicon.json", jmdict_path=SYN / "mini_jmdict.xml",
        embedder="lexicon", llm_chain=chain)


def test_full_analysis_pass_with_mock(tmp_path):
    chain = ChainClient([EchoAnalysisMock()])
    b = run_compile(_cfg(tmp_path, chain), log=lambda s: None)
    n_groups = b.db.execute(
        "SELECT COUNT(DISTINCT group_id) c FROM alignment").fetchone()["c"]
    n_analysis = b.db.execute("SELECT COUNT(*) c FROM analysis").fetchone()["c"]
    assert n_analysis == n_groups          # every group got commentary
    row = b.db.execute(
        "SELECT * FROM analysis LIMIT 1").fetchone()
    assert row["analysis_source"] == "mock:echo-analysis"
    for col in ("translation_notes_json", "grammar_highlights_json",
                "nuance_flags_json"):
        json.loads(row[col])               # valid JSON stored
    # gap groups carry drop/addition notes (SPEC: 1↔0 note what was cut/added)
    gaps = b.db.execute("""
        SELECT an.translation_notes_json AS notes, a.relation
        FROM analysis an JOIN alignment a ON a.group_id=an.alignment_group_id
        WHERE a.relation IN ('jp_only','en_only')""").fetchall()
    assert gaps
    for g in gaps:
        types = {n["type"] for n in json.loads(g["notes"])}
        assert ("drop" in types) if g["relation"] == "jp_only" else ("addition" in types)
    assert b.stage_status("stage4_analysis") == "done"
    b.close()


def test_repair_loop_recovers_from_garbled_json(tmp_path):
    chain = ChainClient([EchoAnalysisMock(garble_first_n=1)])
    b = run_compile(_cfg(tmp_path, chain), log=lambda s: None)
    assert b.stage_status("stage4_analysis") == "done"
    assert b.db.execute("SELECT COUNT(*) c FROM analysis").fetchone()["c"] > 0
    b.close()


def test_quota_pause_keeps_partial_work_and_resumes(tmp_path):
    # 1 successful chapter call, then quota: stage pauses, chapter 1 kept
    chain = ChainClient([QuotaAfterNMock(EchoAnalysisMock(), 1)])
    cfg = _cfg(tmp_path, chain)
    log = []
    b = run_compile(cfg, log=log.append)
    assert b.stage_status("stage4_analysis") == "failed"
    assert "quota_exhausted" in (b.db.execute(
        "SELECT detail FROM pipeline_stage WHERE name='stage4_analysis'"
    ).fetchone()["detail"])
    partial = b.db.execute("SELECT COUNT(*) c FROM analysis").fetchone()["c"]
    assert partial > 0                      # chapter 1's rows survived
    assert any("PAUSED" in line for line in log)
    assert b.stage_status("finalize") is None   # pipeline stopped early
    b.close()
    # resume with fresh quota: only chapter 2 is re-asked (chapter 1 skipped)
    cfg.llm_chain = ChainClient([EchoAnalysisMock()])
    b = run_compile(cfg, log=lambda s: None)
    assert b.stage_status("stage4_analysis") == "done"
    assert b.stage_status("finalize") == "done"
    total = b.db.execute("SELECT COUNT(*) c FROM analysis").fetchone()["c"]
    n_groups = b.db.execute(
        "SELECT COUNT(DISTINCT group_id) c FROM alignment").fetchone()["c"]
    assert total == n_groups > partial
    detail = b.db.execute(
        "SELECT detail FROM pipeline_stage WHERE name='stage4_analysis'"
    ).fetchone()["detail"]
    assert "1 already complete" in detail
    b.close()


def test_prompt_contains_both_languages_and_map(tmp_path):
    from parallel_reader.pipeline.stage4_analysis import (_chapter_groups,
                                                          build_chapter_prompt)
    chain = ChainClient([EchoAnalysisMock()])
    b = run_compile(_cfg(tmp_path, chain), log=lambda s: None)
    ch = b.db.execute("SELECT id, idx, title_jp FROM chapter ORDER BY idx").fetchone()
    groups = _chapter_groups(b.db, ch["id"])
    prompt = build_chapter_prompt(ch["idx"], ch["title_jp"], groups)
    assert "星野ハルカ" in prompt           # JP chapter text present
    assert "Haruka Hoshino" in prompt       # EN chapter text present
    assert "ALIGNMENT_MAP_JSON:" in prompt
    assert '"relation"' in prompt
    b.close()
