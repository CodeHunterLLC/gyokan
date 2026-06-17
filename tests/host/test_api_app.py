"""FULL HTTP-level API coverage — auto-activates on host (`pip install
fastapi httpx`). Skipped in the offline sandbox. Zero new code needed on
host: just run pytest and read failures."""
import json
from pathlib import Path

import pytest

fastapi = pytest.importorskip("fastapi")
pytest.importorskip("httpx")          # TestClient transport

from fastapi.testclient import TestClient  # noqa: E402

from parallel_reader.api.app import create_app  # noqa: E402
from parallel_reader.llm.chain import ChainClient  # noqa: E402
from parallel_reader.llm.mock import StaticMock  # noqa: E402
from parallel_reader.pipeline.runner import PipelineConfig  # noqa: E402
from parallel_reader.pipeline.runner import compile as run_compile  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
SYN = ROOT / "testdata" / "synthetic"


@pytest.fixture()
def client(tmp_path):
    cfg = PipelineConfig(
        jp_epub=SYN / "book_jp.epub", en_epub=SYN / "book_en.epub",
        bundle_path=tmp_path / "synthetic.sqlite", tokenizer="fixture",
        lexicon_path=SYN / "lexicon.json", jmdict_path=SYN / "mini_jmdict.xml",
        embedder="lexicon", analysis=False, audio=True)
    run_compile(cfg, log=lambda s: None).close()
    app = create_app(bundles_dir=tmp_path, srs_db=tmp_path / "srs.sqlite",
                     ask_chain=ChainClient([StaticMock("mock answer",
                                                       name="m")]))
    return TestClient(app)


def test_bundle_catalog_and_download(client):
    cat = client.get("/bundles").json()
    assert cat[0]["id"] == "synthetic"
    assert cat[0]["has_audio"] is True
    assert cat[0]["audio_size_bytes"] > 0
    res = client.get("/bundles/synthetic")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("application/vnd.sqlite3")
    assert len(res.content) > 10000
    assert client.get("/bundles/nope").status_code == 404


def test_audio_endpoints(client):
    m = client.get("/bundles/synthetic/audio").json()
    assert len(m) == 59
    res = client.get(f"/bundles/synthetic/audio/{m[0]['path']}")
    assert res.status_code == 200
    assert res.headers["content-type"] == "audio/wav"
    assert client.get(
        "/bundles/synthetic/audio/../../etc/passwd").status_code in (404, 400)


def test_ask_roundtrip_and_cache(client):
    body = {"bundle_id": "synthetic", "scope_type": "paragraph",
            "scope_id": 1, "question": "what is this?"}
    r1 = client.post("/ask", json=body).json()
    assert r1["answer"] == "mock answer" and r1["cached"] is False
    r2 = client.post("/ask", json=body).json()
    assert r2["cached"] is True
    assert client.post("/ask", json={**body, "bundle_id": "nope"}
                       ).status_code == 404


def test_srs_sync_endpoint(client):
    payload = {"device_id": "t", "cards": [{
        "id": "c1", "book_id": "synthetic", "front_config": {},
        "fields": {"lemma": "星"}, "fsrs_state": {}, "due": "2026-01-01",
        "deleted": False, "updated_at": "2026-01-01T00:00:00Z"}],
        "review_logs": []}
    res = client.post("/srs/sync", json=payload).json()
    assert res["applied"] == 1
    assert len(res["cards"]) == 1


def test_ingest_endpoint_runs_job(client, tmp_path, monkeypatch):
    monkeypatch.setenv("LEXICON_PATH", str(SYN / "lexicon.json"))
    res = client.post("/ingest", params={
        "jp": str(SYN / "book_jp.epub"), "en": str(SYN / "book_en.epub"),
        "output": "job1", "tokenizer": "fixture", "embedder": "lexicon",
        "analysis": "false", "audio": "false"})
    job_id = res.json()["job_id"]
    assert res.json()["bundle_id"] == "job1"
    import time
    st = None
    for _ in range(300):
        st = client.get(f"/ingest/{job_id}").json()
        if st["status"] in ("done", "failed"):
            break
        time.sleep(0.1)
    assert st is not None
    assert st["status"] == "done", st


def test_ingest_upload_endpoint(client, tmp_path, monkeypatch):
    monkeypatch.setenv("LEXICON_PATH", str(SYN / "lexicon.json"))
    with open(SYN / "book_jp.epub", "rb") as jp, open(SYN / "book_en.epub", "rb") as en:
        res = client.post("/ingest/upload", data={
            "output": "from-upload",
            "tokenizer": "fixture",
            "embedder": "lexicon",
            "analysis": "false",
            "audio": "true",
            "tts_engine": "stub",
        }, files={
            "jp": ("book_jp.epub", jp, "application/epub+zip"),
            "en": ("book_en.epub", en, "application/epub+zip"),
        })
    assert res.status_code == 200
    body = res.json()
    job_id = body["job_id"]
    assert body["bundle_id"] == "from-upload"
    import time
    for _ in range(150):
        st = client.get(f"/ingest/{job_id}").json()
        if st["status"] in ("done", "failed"):
            break
        time.sleep(0.1)
    assert st["status"] == "done"
    row = next(b for b in client.get("/bundles").json() if b["id"] == "from-upload")
    assert row["has_audio"] is True
    assert (tmp_path / "uploads" / "from-upload" / "jp.epub").exists()


def test_tts_endpoint(client, monkeypatch):
    from parallel_reader.audio import edge_tts

    async def fake(text, voice):
        return b"\xff\xfb" + b"0" * 32

    monkeypatch.setattr(edge_tts, "synthesize_edge_mp3", fake)
    res = client.post("/tts", json={
        "text": "Cherry blossoms.",
        "voice": "en-US-AriaNeural",
    })
    assert res.status_code == 200
    assert res.headers["content-type"] == "audio/mpeg"
    assert len(res.content) > 10


def test_tts_endpoint_empty_audio(client, monkeypatch):
    from parallel_reader.audio import edge_tts

    async def fake(text, voice):
        return b""

    monkeypatch.setattr(edge_tts, "synthesize_edge_mp3", fake)
    res = client.post("/tts", json={"text": "x", "voice": "en-US-AriaNeural"})
    assert res.status_code == 204

