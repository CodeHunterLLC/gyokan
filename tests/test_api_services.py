import time
from pathlib import Path

from parallel_reader.api.services import (IngestManager, bundle_path,
                                          list_bundles)
from parallel_reader.pipeline.runner import PipelineConfig
from parallel_reader.pipeline.runner import compile as run_compile

ROOT = Path(__file__).resolve().parent.parent
SYN = ROOT / "testdata" / "synthetic"


def _compile_into(d: Path, name="synthetic"):
    cfg = PipelineConfig(
        jp_epub=SYN / "book_jp.epub", en_epub=SYN / "book_en.epub",
        bundle_path=d / f"{name}.sqlite",
        tokenizer="fixture", lexicon_path=SYN / "lexicon.json",
        jmdict_path=SYN / "mini_jmdict.xml", embedder="lexicon", analysis=False)
    run_compile(cfg, log=lambda s: None).close()
    return cfg


def test_list_bundles(tmp_path):
    assert list_bundles(tmp_path) == []
    _compile_into(tmp_path)
    (tmp_path / "garbage.sqlite").write_bytes(b"not a database")
    items = list_bundles(tmp_path)
    assert len(items) == 1            # garbage skipped, not fatal
    b = items[0]
    assert b["id"] == "synthetic"
    assert b["title_jp"] == "星見高校の屋上で"
    assert b["counts"]["paragraph"] == 118
    assert b["size_bytes"] > 10000
    assert b["has_audio"] is False
    assert b["audio_size_bytes"] == 0


def test_list_bundles_with_audio_pack(tmp_path):
    cfg = PipelineConfig(
        jp_epub=SYN / "book_jp.epub", en_epub=SYN / "book_en.epub",
        bundle_path=tmp_path / "audio.sqlite",
        tokenizer="fixture", lexicon_path=SYN / "lexicon.json",
        jmdict_path=SYN / "mini_jmdict.xml", embedder="lexicon",
        analysis=False, audio=True, tts_engine="stub")
    run_compile(cfg, log=lambda s: None).close()
    b = list_bundles(tmp_path)[0]
    assert b["has_audio"] is True
    assert b["audio_size_bytes"] > 0
    assert b["audio_segments"] > 0


def test_make_ingest_config_audio_defaults(tmp_path, monkeypatch):
    from parallel_reader.api.services import make_ingest_config
    monkeypatch.setenv("INGEST_AUDIO", "true")
    monkeypatch.setenv("INGEST_TTS_ENGINE", "stub")
    cfg = make_ingest_config(
        tmp_path, jp=SYN / "book_jp.epub", en=SYN / "book_en.epub",
        output="my-book", tokenizer="fixture", embedder="lexicon",
        lexicon_path=SYN / "lexicon.json")
    assert cfg.audio is True
    assert cfg.tts_engine == "stub"
    assert cfg.en_tts_engine == "stub"
    assert cfg.en_tts_voice == "william.M"
    assert cfg.bundle_path == tmp_path / "my-book.sqlite"


def test_bundle_path_traversal_refused(tmp_path):
    _compile_into(tmp_path)
    assert bundle_path(tmp_path, "synthetic") is not None
    assert bundle_path(tmp_path, "../synthetic") is None
    assert bundle_path(tmp_path, "a/b") is None
    assert bundle_path(tmp_path, "missing") is None


def test_ingest_manager_runs_job(tmp_path):
    cfg = PipelineConfig(
        jp_epub=SYN / "book_jp.epub", en_epub=SYN / "book_en.epub",
        bundle_path=tmp_path / "job.sqlite",
        tokenizer="fixture", lexicon_path=SYN / "lexicon.json",
        jmdict_path=SYN / "mini_jmdict.xml", embedder="lexicon", analysis=False)
    mgr = IngestManager()
    job = mgr.submit(cfg)
    for _ in range(200):
        if mgr.get(job.id).status in ("done", "failed"):
            break
        time.sleep(0.1)
    assert mgr.get(job.id).status == "done"
    assert (tmp_path / "job.sqlite").exists()
    assert any("finalize" in line for line in job.log)


def test_ingest_manager_failed_job(tmp_path):
    cfg = PipelineConfig(
        jp_epub=tmp_path / "missing.epub", en_epub=SYN / "book_en.epub",
        bundle_path=tmp_path / "bad.sqlite")
    mgr = IngestManager()
    job = mgr.submit(cfg)
    for _ in range(100):
        if mgr.get(job.id).status in ("done", "failed"):
            break
        time.sleep(0.05)
    assert mgr.get(job.id).status == "failed"
    assert "FileNotFoundError" in job.detail
