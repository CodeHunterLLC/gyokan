"""stage5 orchestration end-to-end against stubs + real ffmpeg."""
import json
from pathlib import Path

from parallel_reader.audio.stubs import StubTTSEngine
from parallel_reader.pipeline.runner import PipelineConfig
from parallel_reader.pipeline.runner import compile as run_compile

ROOT = Path(__file__).resolve().parent.parent.parent
SYN = ROOT / "testdata" / "synthetic"


def _cfg(tmp_path, **kw):
    return PipelineConfig(
        jp_epub=SYN / "book_jp.epub", en_epub=SYN / "book_en.epub",
        bundle_path=tmp_path / "b.sqlite", tokenizer="fixture",
        lexicon_path=SYN / "lexicon.json", jmdict_path=SYN / "mini_jmdict.xml",
        embedder="lexicon", analysis=False, audio=True, **kw)


def _fake_m4b(tmp_path):
    return StubTTSEngine().synthesize("fake audiobook", "en", "v",
                                      tmp_path / "book.wav")


def test_tts_only_pass(tmp_path):
    b = run_compile(_cfg(tmp_path), log=lambda s: None)
    segs = b.db.execute(
        "SELECT * FROM audio_segment WHERE lang='jp'").fetchall()
    n_jp = b.db.execute(
        "SELECT COUNT(*) c FROM paragraph WHERE lang='jp'").fetchone()["c"]
    assert len(segs) == n_jp == 59
    audio_dir = Path(str(tmp_path / "b")) .with_suffix(".audio")
    for s in segs:
        assert s["source"] == "tts" and s["start_ms"] == 0
        assert s["end_ms"] > 0
        assert (audio_dir / s["file_ref"]).exists()
    assert b.stage_status("stage5_audio") == "done"
    b.close()


def test_m4b_alignment_plus_jp_tts(tmp_path):
    m4b = _fake_m4b(tmp_path)
    b = run_compile(_cfg(tmp_path, en_audiobook=m4b), log=lambda s: None)
    en = b.db.execute(
        "SELECT * FROM audio_segment WHERE lang='en' ORDER BY start_ms").fetchall()
    n_en = b.db.execute(
        "SELECT COUNT(*) c FROM paragraph WHERE lang='en'").fetchone()["c"]
    assert len(en) == n_en
    prev = 0
    for s in en:
        assert s["source"] == "m4b" and s["file_ref"] == "en/book.m4a"
        assert s["start_ms"] >= prev
        prev = s["end_ms"]
        if s["words_json"]:
            words = json.loads(s["words_json"])
            assert all(len(w) == 3 for w in words)
    audio_dir = Path(str(tmp_path / "b")).with_suffix(".audio")
    assert (audio_dir / "en" / "book.m4a").exists()
    assert b.db.execute(
        "SELECT COUNT(*) c FROM audio_segment WHERE lang='jp'").fetchone()["c"] == 59
    b.close()


def test_stage5_idempotent_reuses_tts_files(tmp_path):
    cfg = _cfg(tmp_path)
    b = run_compile(cfg, log=lambda s: None)
    audio_dir = Path(str(tmp_path / "b")).with_suffix(".audio")
    wav = next((audio_dir / "jp").glob("*.wav"))
    mtime = wav.stat().st_mtime_ns
    b.close()
    cfg.force_stages = ["stage5_audio"]
    b = run_compile(cfg, log=lambda s: None)
    assert wav.stat().st_mtime_ns == mtime          # reused, not regenerated
    n = b.db.execute("SELECT COUNT(*) c FROM audio_segment").fetchone()["c"]
    assert n == 59                                   # rows not duplicated
    b.close()


def test_audio_pack_services(tmp_path):
    from parallel_reader.api.services import (audio_file_path,
                                              audio_pack_manifest)
    cfg = PipelineConfig(
        jp_epub=SYN / "book_jp.epub", en_epub=SYN / "book_en.epub",
        bundle_path=tmp_path / "synthetic.sqlite", tokenizer="fixture",
        lexicon_path=SYN / "lexicon.json", jmdict_path=SYN / "mini_jmdict.xml",
        embedder="lexicon", analysis=False, audio=True)
    run_compile(cfg, log=lambda s: None).close()
    m = audio_pack_manifest(tmp_path, "synthetic")
    assert m and len(m) == 59
    assert all(x["path"].startswith("jp/") and x["size_bytes"] > 0 for x in m)
    p = audio_file_path(tmp_path, "synthetic", m[0]["path"])
    assert p and p.exists()
    assert audio_file_path(tmp_path, "synthetic", "../../etc/passwd") is None
    assert audio_pack_manifest(tmp_path, "nope") is None
